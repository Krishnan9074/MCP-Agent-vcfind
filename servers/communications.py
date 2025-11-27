from fastmcp import FastMCP
from typing import Optional
import json

mcp = FastMCP("CommsService")

# In-memory "Database" for demo purposes
drafts = {}

@mcp.tool()
def draft_email(recipient: str, subject: str, body: str) -> str:
    """Creates a draft email and returns a Draft ID."""
    draft_id = f"draft_{len(drafts) + 1}"
    drafts[draft_id] = {
        "to": recipient,
        "subject": subject,
        "body": body,
        "status": "draft"
    }
    return f"Email saved as Draft ID: {draft_id}. Review it before sending."

@mcp.tool()
def read_draft(draft_id: str) -> str:
    """Reads the content of a specific draft."""
    draft = drafts.get(draft_id)
    if not draft:
        return "Draft not found."
    return json.dumps(draft, indent=2)

@mcp.tool()
def send_email(draft_id: str) -> str:
    """
    Sends the email with the given Draft ID. 
    (MOCKED: Prints to console for safety)
    """
    draft = drafts.get(draft_id)
    if not draft:
        return "Error: Draft ID not found."
    
    # Production: Insert SMTP/Gmail/SendGrid code here
    print(f"\n{'='*20} SENDING EMAIL {'='*20}")
    print(f"To: {draft['to']}")
    print(f"Subject: {draft['subject']}")
    print(f"Body: \n{draft['body']}")
    print(f"{'='*50}\n")
    
    draft['status'] = 'sent'
    return f"Email {draft_id} successfully sent to {draft['to']}"

if __name__ == "__main__":
    mcp.run()