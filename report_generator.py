from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

def create_report(insights, filename=None):
    output = BytesIO()
    styles = getSampleStyleSheet()
    story = [Paragraph('AI Data Analysis Report', styles['Title']), Spacer(1, 12)]
    for insight in insights:
        story.extend([Paragraph(escape(str(insight)), styles['BodyText']), Spacer(1, 8)])
    SimpleDocTemplate(output, pagesize=letter).build(story)
    content = output.getvalue()
    if filename is not None:
        with open(filename, 'wb') as file:
            file.write(content)
        return filename
    return content
