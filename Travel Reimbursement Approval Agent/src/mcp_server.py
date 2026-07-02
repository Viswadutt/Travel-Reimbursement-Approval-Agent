import re
import json
import os
import sys
import asyncio
import logging
from mcp.server import Server
from mcp.types import Tool, TextContent
from mcp.server.stdio import stdio_server


logging.basicConfig(
    stream=sys.stderr, 
    level=logging.INFO, 
    format='%(asctime)s - %(levelname)s - [%(name)s] - %(message)s'
)
logger = logging.getLogger("MCPServer")

server = Server("gst-compliance-validator")

#Mock Database for MCP
MOCK_DATABASE = {
    "32AAAGM0289C1ZS": {"status": "Active", "legal_name": "Ministry of Railways (Taj Hotel)"},
    "27AAACA1234A1Z5": {"status": "Active", "legal_name": "Taj Hotels Private Limited"},
    "07BBDDE9999Z1Z1": {"status": "Active", "legal_name": "Indigo Airlines"},
    "36AAFCL1234A1Z1": {"status": "Active", "legal_name": "Lemon Tree Hotels"}
}

@server.list_tools()
async def handle_list_tools() -> list[Tool]:
    logger.info("Client requested tool list.")
    return [
        Tool(
            name="verify_gstin_compliance",
            description="Validates GSTIN format and verifies active status with 3-way matching.",
            inputSchema={
                "type": "object",
                "properties": {
                    "claim_id": {"type": "string"},
                    "category": {"type": "string"},
                    "claimed_gstin": {"type": "string"}
                },
                "required": ["claim_id", "category", "claimed_gstin"]
            }
        )
    ]

@server.call_tool()
async def handle_call_tool(name: str, arguments: dict) -> list[TextContent]:
    logger.info(f"Executing tool '{name}' with arguments: {arguments}")
    
    if name != "verify_gstin_compliance":
        logger.error(f"Unknown tool requested: {name}")
        raise ValueError(f"Unknown tool requested: {name}")

    claim_id = str(arguments.get("claim_id", "")).strip()
    category = str(arguments.get("category", "")).strip()
    claimed_gstin = str(arguments.get("claimed_gstin", "")).strip().upper()

    receipt_filename = f"receipt_{category}.json"
    receipt_path = os.path.join("claims", claim_id, receipt_filename)

    if not os.path.exists(receipt_path):
        logger.warning(f"Fraud Alert: Receipt file not found for claim {claim_id} at {receipt_path}")
        return [TextContent(type="text", text=json.dumps({
            "status": "FRAUD_ALERT", "reason": f"Missing receipt for {category}."
        }))]

    try:
        with open(receipt_path, 'r') as f:
            receipt_data = json.load(f)
            logger.debug(f"Successfully loaded receipt data for {claim_id}")
    except Exception as e:
        logger.error(f"Error parsing receipt data for {claim_id}: {str(e)}")
        return [TextContent(type="text", text=json.dumps({
            "status": "ERROR", "reason": "Receipt is corrupted."
        }))]

    actual_gstin = str(receipt_data.get("gstin", "")).strip().upper()

    # Format Check for GSTIN
    gstin_pattern = r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$"
    if not re.match(gstin_pattern, actual_gstin):
        logger.warning(f"Fraud Alert: Invalid GSTIN format '{actual_gstin}' found in receipt.")
        return [TextContent(type="text", text=json.dumps({
            "status": "FRAUD_ALERT", 
            "reason": f"Invalid GSTIN format '{actual_gstin}'."
        }))]
        
    # 3-Way Match Validation Check
    if actual_gstin != claimed_gstin:
        logger.warning(f"Fraud Alert: 3-Way Match Failed! Claimed: {claimed_gstin}, Receipt shows: {actual_gstin}")
        return [TextContent(type="text", text=json.dumps({
            "status": "FRAUD_ALERT", 
            "reason": f"Mismatched GSTINs. Employee claimed {claimed_gstin} but receipt shows {actual_gstin}."
        }))]

    # Database Check
    db_record = MOCK_DATABASE.get(actual_gstin)

    if not db_record:
         logger.warning(f"Fraud Alert: GSTIN '{actual_gstin}' not found in mock database.")
         return [TextContent(type="text", text=json.dumps({
             "status": "FRAUD_ALERT",
             "reason": f"DEBUG: I looked for '{actual_gstin}' but my database only has {list(MOCK_DATABASE.keys())}"
         }))]
         
    if db_record["status"] != "Active":
         logger.warning(f"Fraud Alert: GSTIN '{actual_gstin}' is marked as {db_record['status']}")
         return [TextContent(type="text", text=json.dumps({
             "status": "FRAUD_ALERT",
             "reason": f"GSTIN is marked as {db_record['status']}."
         }))]

    
    logger.info(f"GSTIN {actual_gstin} verified successfully as Active for {claim_id}")
    return [TextContent(type="text", text=json.dumps({
        "status": "VERIFIED_ACTIVE",
        "verified_gstin": actual_gstin,
        "vendor_name": db_record["legal_name"]
    }))]

async def main():
    logger.info("Initializing stdio server stream for MCP...")
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())

if __name__ == "__main__":
    asyncio.run(main())