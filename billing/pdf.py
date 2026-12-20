from django.conf import settings
from django.http import HttpResponse
from django.template.loader import render_to_string
from weasyprint import HTML


def render_document_pdf(request, document, title):
    """Render a quote or invoice as a PDF response shown inline in the browser."""
    html = render_to_string(
        "billing/pdf/document.html",
        {"doc": document, "title": title, "garage": settings.GARAGE},
        request=request,
    )
    # The template is self-contained (inline CSS, system fonts), so no base_url is needed.
    pdf = HTML(string=html).write_pdf()
    response = HttpResponse(pdf, content_type="application/pdf")
    filename = f"{title.lower()}-{document.number}.pdf"
    response["Content-Disposition"] = f'inline; filename="{filename}"'
    return response
