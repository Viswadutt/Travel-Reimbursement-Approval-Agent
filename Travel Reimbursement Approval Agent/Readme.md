# AI Travel Reimbursement Approval Agent

The **AI Travel Reimbursement Approval Agent** is an  agentic AI system designed to automate the review and approval of employee travel expense claims. The system evaluates claims against corporate travel policies, validates receipt authenticity through GSTIN (Goods and Services Tax Identification Number) verification, and applies dynamic approval rules with configurable exception handling.

This prototype demonstrates a robust multi-agent workflow architecture using the Google Agent Development Kit (ADK) and the Model Context Protocol (MCP) for secure external database access, ensuring fraud detection and policy compliance while minimizing hallucination risks in financial calculations.


## 1. Project Overview

### 1.1 Purpose

The system automates the time-consuming manual review process of travel expense claims by:
- Validating expense amounts against policy limits
- Verifying receipt authenticity and vendor legitimacy
- Detecting fraudulent claims through GSTIN cross-validation
- Applying business rules and exception handling
- Generating detailed audit reports with confidence scores

### 1.2 Key Features

- **Multi-Agent Architecture:** Separates fact-gathering (Auditor) from decision-making (Manager)
- **Fraud Detection:** 3-way matching (Claim vs. Receipt vs. Database) via MCP integration
- **Structured Output:** JSON-based responses with confidence scores and reason codes
- **Policy Flexibility:** Dynamic rule application with manager exception handling


## 2 Directory Descriptions

### `src/` - Source Code
| File | Purpose |
|------|---------|
| `agent.py` | Core agent orchestration; implements Auditor and Manager agents |
| `mcp_server.py` | MCP server for secure GSTIN validation against mock database |
| `tools.py` | Tool definitions: `get_policy_limits()`, `check_receipt_requirements()` |
| `schemas.py` | JSON schema definitions for structured agent outputs |

### `data/` - Static Data
| File | Purpose |
|------|---------|
| `policy.md` | Corporate travel policy (concise, context-window friendly) |
| `limits.json` | Policy limits by expense category (flights, hotels, meals, etc.) |

### `claims/` - Sample Claims Database
Each claim folder contains:
- `claim.json` - Employee info, expense summary, and GSTIN details
- `receipt_*.json` - Structured receipt data (OCR-extracted)


## 3. Architectural Design

The system implements a sequential two-agent workflow:

```
┌─────────────────────────────────────────────────────────────┐
│                    USER INPUT (Claim ID)                     │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│              AUDITOR AGENT (Fact Gathering)                  │
├─────────────────────────────────────────────────────────────┤
│ • Calls get_policy_limits() tool                             │
│ • Calls verify_gstin_compliance() via MCP for each receipt   │
│ • Calculates mathematical variance                           │
│ • Checks receipt requirements                                │
│ • Outputs: Structured Audit Fact Report                      │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│             MANAGER AGENT (Decision Making)                  │
├─────────────────────────────────────────────────────────────┤
│ • Reads Auditor's Fact Report                                │
│ • Applies business rules and exceptions                      │
│ • Generates JSON decision with:                              │
│   - decision (Approve/Reject/Manual Review)                  │
│   - approved_amount, deductions                              │
│   - confidence_score, reason_codes                           │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                  FINAL DECISION OUTPUT                        │
│        (Markdown Report + JSON Metadata)                      │
└─────────────────────────────────────────────────────────────┘
```

## 4. Setup & Installation

### 4.1 Prerequisites

- Python 3.9 or higher
- Google Gemini API key
- pip (Python package manager)

### 4.2 Installation Steps

1. **Clone/Download the Project**
   ```bash
   cd "Your folder"
   ```

2. **Create Virtual Environment (Recommended)**
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows
   ```

3. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure API Key**
   Create a `.env` file in the project root:
   ```
   GEMINI_API_KEY=your_actual_api_key_here
   ```

## 5. Usage Guide

### 5.1 Interactive Web UI (Streamlit)

**Purpose:** Review individual claims interactively

**Command:**
```bash
streamlit run app.py
```

**Features:**
- Dropdown to select claim ID
- View claim JSON and receipt files
- Input Gemini API key in sidebar
- Run agent pipeline with one click
- View formatted decision report

**Access:** Open browser to `http://localhost:8501`

### 5.2 Batch Evaluation Script

**Purpose:** Process multiple claims with rate limit handling

**Command:**
```bash
python evaluate_batch.py
```

**Configuration Options:**
```python
# Process first 2 claims (default)
run_batch_evaluation(max_claims=2, delay_between_claims=15.0)

# Process all claims
run_batch_evaluation(max_claims=None, delay_between_claims=15.0)

# Increase delay to avoid rate limits
run_batch_evaluation(max_claims=None, delay_between_claims=30.0)
```

**Features:**
- Processes multiple claims sequentially
- Configurable delays between claims
- Rate limit detection and graceful pause
- Progress indicators
- Summary report with success/failure counts
 

## 6. Assumptions & Limitations

### 6.1 Design Assumptions

1. **Pre-processed OCR Data**
   - Receipt images have been converted to structured JSON by OCR pipeline
   - Data quality is sufficient for validation

2. **Mock GSTIN Database**
   - Uses local dictionary for demonstration
   - In production, would connect to real government tax database

3. **Concise Policy Document**
   - Travel policy fits within LLM context window
   - Assumes well-structured, concise policy text

4. **Synchronous Processing**
   - Claims are processed sequentially
   - Suitable for batch operations, not real-time high throughput

### 6.2 Known Limitations

| Limitation | Impact | Future Solution |
|-----------|--------|-----------------|
| No multimodal receipt analysis | Relies on pre-processed data | Integrate Gemini 1.5 Pro vision |
| Static policy document | Inefficient for large policies | Implement Agentic RAG with vector DB |
| Synchronous Streamlit UI | Blocks on long operations | Migrate to FastAPI + Celery workers |
| Mock GSTIN database | Not production-ready | Connect to real government API |
| Free tier rate limits | Limited throughput | Upgrade to paid API plan |


## 7. Future Enhancements (V2.0)

### 7.1 Multimodal Vision
- Analyze raw receipt images (.jpg, .pdf) directly
- Extract data without pre-processing OCR pipeline
- Detect tampered or forged receipts

### 7.2 Agentic RAG
- Vector database for policy document chunks
- Dynamic policy retrieval based on expense type
- Handles 100+ page policies efficiently

### 7.3 Production UI
- FastAPI backend with async request handling
- WebSocket support for real-time updates
- Database integration for claim persistence

### 7.4 Enhanced Fraud Detection
- Receipt image tampering detection
- Vendor reputation scoring
- Anomaly detection in expense patterns
- Integration with real government GSTIN API


## 8. Testing

### 8.1 Sample Claims

The `claims/` folder includes 5 test cases:

| Claim ID | Scenario | Expected Result |
|----------|----------|-----------------|
| TRV-01 | Normal approval | Approve |
| TRV-02 | Hotel overage | Manual Review |
| TRV-03 | Vendor mismatch | Manual Review |
| TRV-04 | Multiple expenses | Partial Approve |
| TRV-05 | Flight within limits | Approve |


**For questions or issues, refer to the documentation files or review the inline code comments in `src/agent.py`.**
