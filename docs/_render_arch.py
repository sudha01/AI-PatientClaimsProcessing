from pathlib import Path

ICON_ROOT = Path(
    r"C:\Users\kogan\.vscode\extensions\hediet.vscode-drawio-1.24.0\drawio\src\main\webapp\img\lib\azure2"
)
ICONS = {
    "user": ICON_ROOT / "identity" / "Users.svg",
    "api": ICON_ROOT / "app_services" / "App_Services.svg",
    "worker": ICON_ROOT / "compute" / "Function_Apps.svg",
    "storage": ICON_ROOT / "storage" / "Storage_Accounts.svg",
    "blob": ICON_ROOT / "general" / "Blob_Block.svg",
    "queue": ICON_ROOT / "general" / "Storage_Queue.svg",
    "table": ICON_ROOT / "general" / "Table.svg",
    "ollama": ICON_ROOT / "ai_machine_learning" / "Azure_OpenAI.svg",
    "chroma": ICON_ROOT / "ai_machine_learning" / "Machine_Learning.svg",
}


def inline(key: str) -> str:
    text = ICONS[key].read_text(encoding="utf-8")
    text = text.replace('<?xml version="1.0" encoding="UTF-8"?>', "")
    return text.replace("<svg ", '<svg class="icon" ', 1)


def node(key: str, label: str) -> str:
    return f'<div class="node">{inline(key)}<div class="label">{label}</div></div>'


html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  body {{ margin: 0; background: #ffffff; color: #323130; font-family: Segoe UI, Arial, sans-serif; }}
  .page {{ width: 1360px; height: 860px; padding: 28px 36px; box-sizing: border-box; }}
  h1 {{ margin: 0; color: #0078D4; font-size: 28px; font-weight: 650; }}
  .sub {{ margin: 6px 0 18px; color: #605e5c; font-size: 15px; }}
  .row {{ display: flex; gap: 18px; }}
  .box {{ border: 2px solid #0078D4; background: #f3f9fd; border-radius: 10px; padding: 14px 16px 18px; }}
  .box h2 {{ margin: 0 0 12px; color: #0078D4; font-size: 16px; }}
  .ai {{ border-color: #5c2d91; background: #f3f2f1; }}
  .ai h2 {{ color: #5c2d91; }}
  .laptop {{ width: 250px; min-height: 680px; }}
  .stack {{ flex: 1; display: flex; flex-direction: column; gap: 18px; }}
  .nodes {{ display: flex; justify-content: space-around; align-items: flex-start; gap: 12px; }}
  .node {{ width: 150px; text-align: center; }}
  .icon {{ width: 64px; height: 64px; }}
  .label {{ margin-top: 8px; font-size: 14px; line-height: 1.25; }}
  .flow {{ margin-top: 14px; font-size: 14px; color: #323130; }}
  .note {{ margin-top: 14px; color: #605e5c; font-size: 13px; }}
</style>
</head>
<body>
  <div class="page">
    <h1>AI Patient Claims Processing</h1>
    <div class="sub">Local demo. Floci emulates Azure Blob, Queue, and Table on localhost:4577.</div>
    <div class="row">
      <section class="box laptop">
        <h2>Laptop</h2>
        <div class="nodes" style="flex-direction:column;align-items:center;gap:28px;margin-top:24px;">
          {node("user", "Reviewer")}
          {node("api", "FastAPI")}
          {node("worker", "LangGraph worker")}
        </div>
      </section>
      <div class="stack">
        <section class="box">
          <h2>Floci Azure emulator :4577</h2>
          <div class="nodes">
            {node("storage", "Storage account")}
            {node("blob", "Blob claims-inbound")}
            {node("queue", "Queue claim-jobs")}
            {node("table", "Table claims")}
          </div>
          <div class="flow">FastAPI stores the PDF, writes UPLOADED, and enqueues the document id. The worker writes SUCCEEDED or NEEDS_REVIEW.</div>
        </section>
        <section class="box ai">
          <h2>Local AI</h2>
          <div class="nodes">
            {node("ollama", "Ollama llama3.2")}
            {node("chroma", "Chroma policy vectors")}
          </div>
          <div class="flow">The worker reads the PDF, asks Ollama for JSON, and retrieves policy rules from Chroma.</div>
        </section>
      </div>
    </div>
    <div class="note">Ollama and Chroma run on the laptop. The same Blob, Queue, and Table calls point at a real Azure storage account later.</div>
  </div>
</body>
</html>
"""
out = Path(r"C:\2027\AI-PatientClaimsProcessing\docs\patient-claims-architecture.html")
out.write_text(html, encoding="utf-8")
print(out)
