import os
import json
import asyncio
import logging
from datetime import datetime
from google.genai import types
from google.adk.agents.llm_agent import Agent
from google.adk.workflow import Workflow, START
from google.adk.apps import App
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

from mcp.client.stdio import stdio_client, StdioServerParameters
from mcp.client.session import ClientSession

# Keep your existing tool imports
from src.tools import get_policy_limits, check_receipt_requirements

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def execute_mcp_validation(
    claim_id: str, category: str, claimed_gstin: str
) -> str:
    """Establishes an stdio connection to the local MCP server to validate GSTINs."""
    server_params = StdioServerParameters(command="python", args=["src/mcp_server.py"])

    async with stdio_client(server_params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            result = await session.call_tool(
                "verify_gstin_compliance",
                arguments={
                    "claim_id": claim_id,
                    "category": category,
                    "claimed_gstin": claimed_gstin,
                },
            )
            return result.content[0].text


async def verify_gstin_compliance(claim_id: str, category: str, claimed_gstin: str) -> str:
    """Tool exposed to Gemini for verifying GSTIN structural compliance and 3-way matching."""
    return await execute_mcp_validation(
        claim_id,
        category,
        claimed_gstin,
    )

async def run_compliance_check(claim_id: str) -> str:
    """
    Orchestrates the Auditor and Manager agents to evaluate a reimbursement claim.
    """
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return "❌ Error: Gemini API Key not found."

    # Load claim data
    claim_path = os.path.join(os.getcwd(), "claims", claim_id, "claim.json")
    try:
        with open(claim_path, "r") as f:
            claim_data = f.read()
    except FileNotFoundError:
        return f"❌ Error: Could not find claim file at {claim_path}"

    # Load travel policy
    try:
        with open("data/policy.md", "r") as f:
            travel_policy = f.read()
    except FileNotFoundError:
        return "❌ Error: Could not find policy file at data/policy.md"

    # Aggregate receipt data
    folder_path = os.path.join(os.getcwd(), "claims", claim_id)
    receipt_data_context = ""

    try:
        receipt_files = [f for f in os.listdir(folder_path) if f.startswith("receipt_")]
        for rf in receipt_files:
            with open(os.path.join(folder_path, rf), "r") as f:
                receipt_content = f.read()
                receipt_data_context += (
                    f"\n\n--- CONTENT OF {rf} ---\n{receipt_content}\n"
                )
    except Exception as e:
        logger.warning(f"Could not load receipts: {str(e)}")
        receipt_data_context = "[No receipts found]"


    # Define Agent System Prompts
    auditor_instruction = f"""
You are an expert Expense Compliance Auditor. You do NOT make final approval decisions.
Your ONLY job is to gather facts, call tools, do math, and output an 'Audit Fact Report'.

## Input Data
- Claim Data: {claim_data}
- Receipt Files: {receipt_data_context}

## Workflow
1. Call `get_policy_limits` to find the exact financial caps for the categories in this claim.
2. Call `verify_gstin_compliance` for EVERY expense that has a receipt to check for fraud/validity. 
   CRITICAL: You MUST extract the `gstin` from the employee's claim data and pass it as the `claimed_gstin` argument.
   CRITICAL: Cross-check the verified vendor legal name returned by the tool against the vendor name submitted in the claim/receipt.
3. Calculate the exact mathematical variance. (e.g., "Hotel cost 5000, Limit is 4000. Overage is 1000 or 25%").
4. Check if required receipts are missing using `check_receipt_requirements`.

## Output Format
Output a strictly factual "Audit Fact Report" detailing:
- Policy Limits found.
- Exact mathematical overages/underages (in amounts and percentages).
- The explicit output of the GSTIN verification tools (e.g., VERIFIED_ACTIVE or FRAUD_ALERT).
- Vendor Name Status (e.g., "Match" or "Mismatch: Claimed 'X' but GSTIN belongs to 'Y'").
- Missing documents.
DO NOT say "Approve", "Reject", or "Manual Review". Leave decisions to the Manager.
"""

    manager_instruction = f"""
You are the Approval Manager. You have the authority to interpret policy and make business exceptions.

## Context
COMPANY POLICY: {travel_policy}

## Your Job
Read the Original Claim (pay attention to the 'purpose' or 'description') and the Auditor's Fact Report.
Make the final decision based on standard policy AND the following Manager Exception Rules.

## Manager Exception Rules (Apply these strictly):
1. THE CLIENT OVERAGE RULE: If an expense exceeds the policy limit by UP TO 15%, AND the claim's purpose mentions "client", "customer", "pitch", or "business acquisition", you have the authority to APPROVE the full amount.
2. STANDARD OVERAGE (PARTIAL APPROVAL): If an expense exceeds the policy limit by UP TO 15%, but DOES NOT have a client context, you must "Partially Approve" the claim. You must approve the expense ONLY up to the policy limit. The `deductions` must be exactly the overage amount (Claimed Amount - Policy Limit). Do NOT deduct the entire expense.
3. THE HARD CAP: If an expense is more than 15% over the limit, it MUST go to "Manual Review", regardless of the purpose.
4. ZERO TOLERANCE FRAUD: If the Auditor reports a "FRAUD_ALERT" on any GSTIN, you MUST "Reject" the entire claim or send to "Manual Review" if ambiguous.
5. VENDOR MISMATCH: If the Auditor reports a mismatch between the claimed vendor name and the verified legal vendor name, you MUST send the claim to "Manual Review" to investigate potential receipt spoofing.

## Output Requirements
Return ONLY a raw JSON dictionary with keys:
- decision (String: "Approve", "Reject", "Manual Review", "Partially Approve")
- approved_amount (Float: The final amount to be paid out)
- deductions (Float: The amount not being paid)
- missing_documents (List of strings)
- rule_basis (String: A clear explanation of your decision, especially if you applied an exception)
- confidence_score (Integer: 0-100 representing how confident you are in this automated decision based on the facts)
- reason_codes (List of Strings: e.g., ["POLICY_LIMIT_EXCEEDED", "GSTIN_FRAUD", "ALL_CLEAR", "CLIENT_EXCEPTION_APPLIED"])
"""

    # Initialize Agents and Workflow
    auditor_agent = Agent(
        model="gemini-3.1-flash-lite",
        name="auditor_agent",
        description="Expense Compliance Auditor - Gathers facts and performs calculations",
        instruction=auditor_instruction,
        tools=[get_policy_limits, check_receipt_requirements, verify_gstin_compliance]
    )

    manager_agent = Agent(
        model="gemini-3.1-flash-lite",
        name="manager_agent",
        description="Approval Manager - Makes final approval decisions",
        instruction=manager_instruction
    )

    
    root_agent = Workflow(
        name="compliance_pipeline", edges=[(START, auditor_agent, manager_agent)]
    )

    # Configure ADK Runner and Session
    app = App(name="travel_reimbursement_agent", root_agent=root_agent)

    runner = Runner(app=app, session_service=InMemorySessionService())

    # Create unique session identifiers
    logger_id_session = f"compliance_check_{claim_id}"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    session_name = f"{logger_id_session}_{timestamp}"

    # Create session for compliance check
    session = await runner.session_service.create_session(
        app_name=runner.app_name, user_id=logger_id_session, session_id=session_name
    )

    # Create the user message with claim context
    user_message = types.Content(
        role="user",
        parts=[
            types.Part(
                text=f"Process this travel reimbursement claim:\n\nClaim ID: {claim_id}\n\nClaim Data:\n{claim_data}"
            )
        ],
    )

    try:
        logger.info(f"Starting compliance check for claim: {claim_id}")

        # Run the agent pipeline asynchronously
        async for _ in runner.run_async(
            user_id=logger_id_session,
            session_id=session.id,
            new_message=user_message,
        ):
            pass  # Stream through events

        logger.info(f"Compliance check completed for claim: {claim_id}")

        # Retrieve session state
        updated_session = await runner.session_service.get_session(
            app_name=runner.app_name, user_id=logger_id_session, session_id=session.id
        )

        # Extract the final response from the session
        result_text = ""

        if (
            updated_session
            and hasattr(updated_session, "events")
            and updated_session.events
        ):
            logger.info(f"Found {len(updated_session.events)} events")

            # Get the last event which should contain the manager agent's response
            for event in reversed(updated_session.events):
                logger.info(f"Event author: {event.author}")


                if (
                    event.author == "manager_agent"
                    and hasattr(event, "content")
                    and event.content
                ):
                    logger.info("Found manager_agent event")

                    if hasattr(event.content, "parts") and event.content.parts:
                        for part in event.content.parts:
                            if hasattr(part, "text") and part.text:
                                result_text = part.text.strip()
                                logger.info(
                                    f"Extracted text from manager_agent: {result_text}..."
                                )
                                break

                if result_text:
                    break

        if not result_text:
            logger.error("No response received from agent pipeline.")
            logger.error(
                f"Session events: {len(updated_session.events) if updated_session and hasattr(updated_session, 'events') else 'No events'}"
            )
            return "❌ Error: Agent pipeline did not return a response. Check server logs for details."

       
        if result_text.startswith("```json"):
            result_text = result_text[7:]
        elif result_text.startswith("```"):
            result_text = result_text[3:]
        if result_text.endswith("```"):
            result_text = result_text[:-3]

        result_text = result_text.strip()


        try:
            final_dict = json.loads(result_text)

            # Determine status emoji based on decision
            decision = final_dict.get("decision", "Unknown")
            if decision == "Approve":
                status_emoji = "✅"
            elif decision == "Manual Review" or decision == "Partially Approve":
                status_emoji = "⚠️"
            else:
                status_emoji = "❌"

            # Format the markdown output
            markdown_output = f"""
### {status_emoji} Final Decision: **{decision}** (Confidence: {final_dict.get("confidence_score", "N/A")}%)

---

**Claim ID:** {claim_id}

**Financial Summary:**
* **Approved Amount:** ₹{final_dict.get("approved_amount", 0):,.2f}
* **Deductions:** ₹{final_dict.get("deductions", 0):,.2f}

**Manager's Notes / Rule Basis:**

_{final_dict.get("rule_basis", "N/A")}_

**Reason Codes:** 
```
{", ".join(final_dict.get("reason_codes", []))}
```

**Missing Documents:** 
{", ".join(final_dict.get("missing_documents", [])) if final_dict.get("missing_documents") else "None"}

---
*Generated at: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}*
"""


            logger.info(f"\n{'='*80}")
            logger.info(f"FINAL COMPLIANCE CHECK RESULT FOR {claim_id}")
            logger.info(f"{'='*80}")
            logger.info(f"Decision: {decision}")
            logger.info(f"Approved Amount: ₹{final_dict.get('approved_amount', 0):,.2f}")
            logger.info(f"Deductions: ₹{final_dict.get('deductions', 0):,.2f}")
            logger.info(f"Confidence Score: {final_dict.get('confidence_score')}%")
            logger.info(f"Reason Codes: {', '.join(final_dict.get('reason_codes', []))}")
            logger.info(f"{'='*80}\n")
            return markdown_output

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse agent response as JSON: {str(e)}")
            logger.info(f"Raw agent response: {result_text}")
            return f"""
### ⚠️ Agent Response (Raw Format)

The agent returned a response but it could not be parsed as structured JSON.

**Raw Output:**
```
{result_text}
```

Please review the output above for details on the compliance check.
"""

    except Exception as e:
        error_type = type(e).__name__
        error_message = f"Compliance check failed: {error_type} - {str(e)}"
        logger.exception(
            f"Error during compliance check for {claim_id}: {error_message}"
        )
        return f"❌ Error: {error_message}"


def run_compliance_check_sync(claim_id: str) -> str:
    """Synchronous wrapper for run_compliance_check to support Streamlit usage."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        # No event loop is running, create one
        return asyncio.run(run_compliance_check(claim_id))
    else:
        import nest_asyncio

        nest_asyncio.apply()
        return asyncio.run(run_compliance_check(claim_id))
