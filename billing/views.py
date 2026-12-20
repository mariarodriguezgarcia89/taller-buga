from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from customers.models import Customer, Vehicle, normalize_plate

from .forms import QuoteForm, QuoteLineFormSet
from .models import CatalogItem, Invoice, Quote
from .pdf import render_document_pdf


class DocumentListMixin:
    """List of quotes or invoices with status tabs and search by number, customer or plate."""

    paginate_by = 20
    all_label = "Todos"

    def get_queryset(self):
        queryset = self.model.objects.select_related("customer", "vehicle").prefetch_related("lines")
        if self.status:
            queryset = queryset.filter(status=self.status)
        for term in self.search_query.split():
            queryset = queryset.filter(
                Q(number__icontains=term)
                | Q(vehicle__plate__icontains=normalize_plate(term))
                | Q(customer__first_name__icontains=term)
                | Q(customer__last_name__icontains=term)
                | Q(customer__company_name__icontains=term)
            )
        return queryset

    @property
    def status(self):
        status = self.request.GET.get("status", "")
        return status if status in self.model.Status.values else ""

    @property
    def search_query(self):
        return self.request.GET.get("q", "").strip()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        counts = dict(self.model.objects.order_by().values_list("status").annotate(total=Count("id")))
        context["status_tabs"] = [("", self.all_label, sum(counts.values()))] + [
            (value, label, counts.get(value, 0)) for value, label in self.model.Status.choices
        ]
        context["current_status"] = self.status
        context["query"] = self.search_query
        return context


class QuoteListView(DocumentListMixin, ListView):
    model = Quote


class InvoiceListView(DocumentListMixin, ListView):
    model = Invoice
    all_label = "Todas"


class InvoiceDetailView(DetailView):
    model = Invoice

    def get_queryset(self):
        return Invoice.objects.select_related("customer", "vehicle", "insurer", "quote").prefetch_related(
            "lines"
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["today"] = timezone.localdate()
        return context


class DocumentPdfView(DetailView):
    """Serve a quote or invoice as a PDF."""

    title = ""

    def get_queryset(self):
        return self.model.objects.select_related("customer", "vehicle", "insurer").prefetch_related("lines")

    def render_to_response(self, context, **response_kwargs):
        return render_document_pdf(self.request, self.object, self.title)


class QuotePdfView(DocumentPdfView):
    model = Quote
    title = "Presupuesto"


class InvoicePdfView(DocumentPdfView):
    model = Invoice
    title = "Factura"


class InvoiceMarkPaidView(View):
    """Mark an invoice as paid on the given date (today by default). POST only."""

    def post(self, request, pk):
        invoice = get_object_or_404(Invoice, pk=pk)
        paid_date = parse_date(request.POST.get("paid_date", "") or "") or None
        try:
            invoice.mark_as_paid(paid_date)
        except ValidationError as error:
            messages.error(request, error.messages[0])
        else:
            messages.success(request, f"Factura {invoice.number} marcada como cobrada.")
        return redirect(invoice)

STATUS_ACTIONS = {
    Quote.Status.SENT: ("Marcar como enviado", "btn-outline-primary", "bi-send"),
    Quote.Status.ACCEPTED: ("Aceptar", "btn-success", "bi-check-lg"),
    Quote.Status.REJECTED: ("Rechazar", "btn-outline-danger", "bi-x-lg"),
}


class QuoteDetailView(DetailView):
    model = Quote

    def get_queryset(self):
        return Quote.objects.select_related("customer", "vehicle", "insurer").prefetch_related("lines")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        quote = self.object
        context["actions"] = [
            (status, *STATUS_ACTIONS[status]) for status in quote.ALLOWED_TRANSITIONS[quote.status]
        ]
        context["invoice"] = getattr(quote, "invoice", None)
        return context


class QuoteFormMixin:
    """Handle the quote header form and its line formset together."""

    model = Quote
    form_class = QuoteForm
    template_name = "billing/quote_form.html"

    def get_formset(self):
        return QuoteLineFormSet(
            self.request.POST or None,
            instance=self.object or Quote(),
            prefix="lines",
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.setdefault("formset", self.get_formset())
        context["form_data"] = self.get_form_data()
        return context

    def get_form_data(self):
        """Data the page script needs: vehicles per customer, discounts and catalog prices."""
        return {
            "discounts": {
                customer.pk: str(customer.insurer.discount_percent if customer.insurer else 0)
                for customer in Customer.objects.select_related("insurer")
            },
            "vehicles": [
                {"id": vehicle.pk, "customer": vehicle.customer_id, "label": str(vehicle)}
                for vehicle in Vehicle.objects.all()
            ],
            "catalog": {
                item.pk: {"description": item.description, "price": str(item.unit_price)}
                for item in CatalogItem.objects.all()
            },
            "vatRate": str(self.object.vat_rate if self.object else Quote._meta.get_field("vat_rate").default),
        }

    def post(self, request, *args, **kwargs):
        self.object = self.get_object() if "pk" in kwargs else None
        form = self.get_form()
        formset = self.get_formset()
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                self.object = form.save()
                formset.instance = self.object
                formset.save()
            messages.success(request, self.success_message.format(number=self.object.number))
            return redirect(self.object)
        return self.render_to_response(self.get_context_data(form=form, formset=formset))


class QuoteCreateView(QuoteFormMixin, CreateView):
    success_message = "Presupuesto {number} creado."


class QuoteUpdateView(QuoteFormMixin, UpdateView):
    success_message = "Cambios del presupuesto {number} guardados."

    def dispatch(self, request, *args, **kwargs):
        quote = get_object_or_404(Quote, pk=kwargs["pk"])
        if not quote.is_editable:
            messages.error(request, "Solo se pueden editar presupuestos en borrador.")
            return redirect(quote)
        return super().dispatch(request, *args, **kwargs)


class QuoteStatusUpdateView(View):
    """Change a quote's status. POST only."""

    def post(self, request, pk):
        quote = get_object_or_404(Quote, pk=pk)
        try:
            quote.change_status(request.POST.get("status", ""))
        except ValidationError as error:
            messages.error(request, error.messages[0])
        else:
            messages.success(request, f"Presupuesto {quote.number}: {quote.get_status_display().lower()}.")
        return redirect(quote)


class QuoteInvoiceCreateView(View):
    """Create the invoice for an accepted quote. POST only."""

    def post(self, request, pk):
        quote = get_object_or_404(Quote, pk=pk)
        try:
            invoice = quote.create_invoice()
        except ValidationError as error:
            messages.error(request, error.messages[0])
        else:
            messages.success(request, f"Factura {invoice.number} creada.")
        return redirect(quote)