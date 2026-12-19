"""Builds docs/Claims-Processing-Demo.pptx (tile-based architecture deck). Run: py docs/build_deck.py"""
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

HERE = Path(__file__).parent
NAVY = RGBColor(0x0B, 0x1F, 0x3A)
BLUE = RGBColor(0x1D, 0x6F, 0xE0)
TEAL = RGBColor(0x0E, 0xA5, 0x9A)
AMBER = RGBColor(0xF5, 0x9E, 0x0B)
RED = RGBColor(0xDC, 0x4C, 0x4C)
PURPLE = RGBColor(0x7C, 0x5C, 0xE0)
GREEN = RGBColor(0x16, 0xA3, 0x4A)
LIGHT = RGBColor(0xF3, 0xF6, 0xFB)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
GREY = RGBColor(0x5B, 0x67, 0x7A)

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]


def text(slide, x, y, w, h, s, size=18, bold=False, color=NAVY, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for i, line in enumerate(s.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        r = p.add_run()
        r.text = line
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = color
        r.font.name = "Segoe UI"
    return tb


def tile(slide, x, y, w, h, title, body="", color=BLUE, tsize=20, bsize=13, fill=None):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.adjustments[0] = 0.08
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill or LIGHT
    shp.line.color.rgb = color
    shp.line.width = Pt(1.5)
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x + 0.18), Inches(y + 0.16), Inches(0.08), Inches(0.45))
    bar.fill.solid()
    bar.fill.fore_color.rgb = color
    bar.line.fill.background()
    text(slide, x + 0.35, y + 0.1, w - 0.5, 0.6, title, tsize, True, NAVY, anchor=MSO_ANCHOR.MIDDLE)
    if body:
        text(slide, x + 0.3, y + 0.72, w - 0.5, h - 0.8, body, bsize, False, GREY)


def solid_tile(slide, x, y, w, h, big, small, color, bigsize=30):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.adjustments[0] = 0.1
    shp.fill.solid()
    shp.fill.fore_color.rgb = color
    shp.line.fill.background()
    text(slide, x, y + 0.2, w, h * 0.55, big, bigsize, True, WHITE, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
    text(slide, x + 0.1, y + h * 0.58, w - 0.2, h * 0.4, small, 13, False, WHITE, PP_ALIGN.CENTER)


def header(slide, title, sub=None, n=None):
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(1.25))
    bg.fill.solid()
    bg.fill.fore_color.rgb = NAVY
    bg.line.fill.background()
    text(slide, 0.6, 0.18, 11.5, 0.6, title, 30, True, WHITE)
    if sub:
        text(slide, 0.6, 0.76, 11.5, 0.4, sub, 15, False, RGBColor(0xB9, 0xC8, 0xE0))
    if n:
        text(slide, 12.2, 6.95, 0.8, 0.4, str(n), 12, False, GREY, PP_ALIGN.RIGHT)
    text(slide, 0.6, 6.95, 8, 0.4, "Patient Claims Processing | synthetic data only", 11, False, GREY)


def new(title, sub=None, n=None):
    s = prs.slides.add_slide(BLANK)
    header(s, title, sub, n)
    return s


# 1. Title
s = prs.slides.add_slide(BLANK)
bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
bg.fill.solid()
bg.fill.fore_color.rgb = NAVY
bg.line.fill.background()
text(s, 0.9, 2.0, 11.5, 1.2, "Patient Claims Processing", 52, True, WHITE)
text(s, 0.9, 3.2, 11.5, 0.8, "AI-assisted claim intake, extraction and review", 26, False, RGBColor(0xB9, 0xC8, 0xE0))
for i, (t, c) in enumerate([("Async", BLUE), ("AI + RAG", PURPLE), ("Cloud-ready", TEAL), ("Synthetic data", AMBER)]):
    solid_tile(s, 0.9 + i * 2.9, 4.6, 2.6, 1.2, t, "", c)
text(s, 0.9, 6.5, 11, 0.4, "Architecture and demo walkthrough", 16, False, RGBColor(0xB9, 0xC8, 0xE0))

# 2. Problem
s = new("The problem", "Claim documents are manual, slow and error-prone", 2)
for i, (t, b, c) in enumerate([
    ("Manual entry", "Staff retype data from PDFs", RED),
    ("Slow turnaround", "Claims wait in a queue for a person", AMBER),
    ("Human error", "Totals and codes get mistyped", RED),
    ("No visibility", "Hard to see status or risk at a glance", PURPLE),
]):
    tile(s, 0.6 + (i % 2) * 6.2, 1.7 + (i // 2) * 2.4, 5.9, 2.1, t, b, c, 24, 18)

# 3. Solution
s = new("The solution", "Upload once. The platform does the rest.", 3)
steps = [("1  Upload", "PDF to API", BLUE), ("2  Extract", "LLM reads fields", PURPLE),
         ("3  Check", "Policy + math rules", TEAL), ("4  Review", "Human confirms", AMBER)]
for i, (t, b, c) in enumerate(steps):
    solid_tile(s, 0.6 + i * 3.15, 2.0, 2.85, 1.9, t, b, c)
tile(s, 0.6, 4.4, 5.9, 2.0, "Outcome", "SUCCEEDED, NEEDS_REVIEW or FAILED, with reasons", GREEN, 22, 16)
tile(s, 6.8, 4.4, 5.9, 2.0, "Value", "Faster intake, fewer errors, full audit trail", BLUE, 22, 16)

# 4. Architecture image
s = new("High-level architecture", "Local runtime today, Azure services tomorrow", 4)
s.shapes.add_picture(str(HERE / "architecture.png"), Inches(1.9), Inches(1.4), height=Inches(5.45))

# 5. Flow tiles
s = new("End-to-end flow", "Async by design: the API never waits for the AI", 5)
flow = [("POST PDF", "UI to FastAPI", BLUE), ("Store", "Blob + Table row", TEAL), ("Enqueue", "Queue claim-jobs", TEAL),
        ("202", "document_id back to UI", BLUE), ("Worker", "Picks the job", PURPLE), ("Extract", "Ollama llama3.2", PURPLE),
        ("Validate", "Chroma rules + math", AMBER), ("Status", "Table updated", GREEN)]
for i, (t, b, c) in enumerate(flow):
    solid_tile(s, 0.6 + (i % 4) * 3.15, 1.7 + (i // 4) * 2.5, 2.85, 2.1, f"{i + 1}. {t}", b, c)
text(s, 0.6, 6.5, 12, 0.4, "UI polls GET /claims/{id} for status. Every step is logged to blob.", 14, False, GREY)

# 6. Worker graph
s = new("LangGraph worker", "A small, testable state machine", 6)
nodes = ["download", "extract_text", "llm_extract", "retrieve_rules", "validate", "save", "index"]
cols = [BLUE, BLUE, PURPLE, PURPLE, AMBER, GREEN, TEAL]
for i, (n, c) in enumerate(zip(nodes, cols)):
    solid_tile(s, 0.45 + i * 1.8, 2.0, 1.65, 1.3, n, "", c, 15)
tile(s, 0.6, 3.9, 3.9, 2.6, "Retry", "Bounded dequeue count (3). Errors go back to the queue.", AMBER, 20, 15)
tile(s, 4.7, 3.9, 3.9, 2.6, "Failure", "FAILED status with a clear error reason", RED, 20, 15)
tile(s, 8.8, 3.9, 3.9, 2.6, "Audit", "One log line per step in blob storage", TEAL, 20, 15)

# 7. AI + RAG
s = new("AI extraction and policy RAG", "Strict output, grounded rules", 7)
tile(s, 0.6, 1.7, 5.9, 2.4, "Structured extraction", "llama3.2 returns JSON. Pydantic validates the schema. Bad JSON or low confidence goes to NEEDS_REVIEW.", PURPLE, 22, 15)
tile(s, 6.8, 1.7, 5.9, 2.4, "Policy RAG", "Policy rules live in a separate Chroma collection. Embeddings use nomic-embed-text.", BLUE, 22, 15)
tile(s, 0.6, 4.4, 5.9, 2.1, "Business check", "gross - insurance paid - discount = patient responsibility", AMBER, 22, 17)
tile(s, 6.8, 4.4, 5.9, 2.1, "OCR fallback", "Scanned pages and image text are read locally (RapidOCR)", TEAL, 22, 15)

# 8. Console
s = new("Claims console", "React + Vite + TypeScript + Tailwind", 8)
for i, (t, b, c) in enumerate([
    ("At a glance", "KPIs, status donuts, confidence bars", BLUE), ("Upload", "Drag and drop PDF claims", TEAL),
    ("Documents", "Review, edit, validate, remove", PURPLE), ("Milestones", "Filter: 7 days, 30 days, all", AMBER),
    ("Risks", "Low confidence, mismatches, failures", RED), ("Logs", "Per-step state log from blob", GREEN)]):
    tile(s, 0.6 + (i % 3) * 4.15, 1.7 + (i // 3) * 2.6, 3.85, 2.3, t, b, c, 22, 15)

# 9. Tech stack
s = new("Technology stack", "Open, local-first, easy to swap", 9)
stack = [("Frontend", "React, TypeScript, Vite, Tailwind", BLUE), ("API", "Python, FastAPI, Pydantic", TEAL),
         ("Orchestration", "LangGraph worker", PURPLE), ("LLM", "Ollama llama3.2", AMBER),
         ("Vectors", "Chroma + nomic-embed-text", PURPLE), ("Storage", "Floci: Blob, Table, Queue", TEAL),
         ("Containers", "Docker: floci-az, floci-az-ui", BLUE), ("Quality", "pytest with fakes (no network)", GREEN)]
for i, (t, b, c) in enumerate(stack):
    tile(s, 0.6 + (i % 4) * 3.1, 1.7 + (i // 4) * 2.5, 2.9, 2.2, t, b, c, 20, 14)
text(s, 0.6, 6.5, 12, 0.4, "Swap points are Python Protocols: LLM client and vector store.", 14, False, GREY)

# 10. Azure path
s = new("Path to Azure", "Same design, managed services", 10)
rows = [("Vite build", "Static Web Apps"), ("FastAPI + worker", "Container Apps + ACR"), ("Floci Blob / Table / Queue", "Blob / Table / Queue Storage"),
        ("Ollama", "Azure OpenAI"), ("Chroma", "Azure AI Search"), ("Local OCR", "Document Intelligence")]
for i, (a, b) in enumerate(rows):
    y = 1.6 + i * 0.85
    solid_tile(s, 0.8, y, 5.0, 0.7, a, "", GREY, 20)
    text(s, 5.9, y, 1.0, 0.7, "->", 26, True, NAVY, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
    solid_tile(s, 7.0, y, 5.4, 0.7, b, "", BLUE, 20)

# 11. Security
s = new("Security and compliance roadmap", "Demo uses synthetic data. Real PHI needs more.", 11)
for i, (t, b, c) in enumerate([
    ("Identity", "Entra ID sign-in, managed identity", BLUE), ("Secrets", "Key Vault, no keys in code", PURPLE),
    ("Network", "VNet and private endpoints", TEAL), ("Data", "Encryption, retention, audit logs", AMBER),
    ("Compliance", "HIPAA BAA, access reviews", RED), ("Monitoring", "App Insights, alerts", GREEN)]):
    tile(s, 0.6 + (i % 3) * 4.15, 1.7 + (i // 3) * 2.6, 3.85, 2.3, t, b, c, 22, 15)

# 12. Roadmap
s = new("What is next", "Hardening and scale", 12)
for i, (t, b, c) in enumerate([
    ("Now", "Working local demo, 25 tests, full audit log", GREEN), ("Next", "Auth, role-based review, multi-claim PDFs", BLUE),
    ("Then", "Azure deployment, CI/CD, observability", PURPLE), ("Later", "Model evaluation, human feedback loop", AMBER)]):
    solid_tile(s, 0.6 + i * 3.15, 2.0, 2.85, 2.2, t, b, c)
tile(s, 0.6, 4.7, 12.1, 1.7, "Known limits", "One PDF = one claim. Local LLM accuracy varies. Policy rules are sample data.", RED, 20, 15)

# 13. Close
s = prs.slides.add_slide(BLANK)
bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
bg.fill.solid()
bg.fill.fore_color.rgb = NAVY
bg.line.fill.background()
text(s, 0.9, 2.6, 11.5, 1.2, "Live demo", 54, True, WHITE)
text(s, 0.9, 3.8, 11.5, 0.8, "Upload > Process > Review > Logs", 26, False, RGBColor(0xB9, 0xC8, 0xE0))
text(s, 0.9, 5.2, 11.5, 0.6, "Questions?", 22, False, WHITE)

out = HERE / "Claims-Processing-Demo.pptx"
prs.save(out)
print("saved", out)
