import os
import json
import streamlit as st

PROJECT_ROOT = os.getcwd()

CLAIMS_DIR = os.path.join(PROJECT_ROOT, "claims")


st.sidebar.success(f"Successfully looking in: {CLAIMS_DIR}")


if os.path.exists(CLAIMS_DIR):
    claim_folders = [
        folder for folder in os.listdir(CLAIMS_DIR) 
        if os.path.isdir(os.path.join(CLAIMS_DIR, folder))
    ]
else:
    st.sidebar.error("Could not find the claims directory!")
    claim_folders = []

selected_claim_id = st.sidebar.selectbox(
    "Select a Sample Claim",
    options=claim_folders
)

st.sidebar.markdown("---")
st.sidebar.subheader("⚙️ Settings")

gemini_api_key = st.sidebar.text_input(
    "Enter Gemini API Key:", type="password",
    help="Paste your Google AI Studio key here."
)

if not gemini_api_key:
    st.sidebar.warning("⚠️ API Key is required to run the agent.")


if selected_claim_id:
    claim_file_path = os.path.join(CLAIMS_DIR, selected_claim_id, "claim.json")
    
    if os.path.exists(claim_file_path):

        with open(claim_file_path, "r") as f:
            claim_data = json.load(f)
            
        st.subheader(f"Claim Data: {selected_claim_id}")
        st.json(claim_data)

        st.subheader("📄 Available Receipts")
        folder_contents = os.listdir(os.path.join(CLAIMS_DIR, selected_claim_id))
        receipt_files = [f for f in folder_contents if f.startswith("receipt_") and f.endswith(".json")]
        
        if receipt_files:
            # Display them in the UI so you know what's being sent to the agent
            st.write(f"Found {len(receipt_files)} receipts: {', '.join(receipt_files)}")
            

            for rf in receipt_files:
                with st.expander(f"View {rf}"):
                    with open(os.path.join(CLAIMS_DIR, selected_claim_id, rf), "r") as f:
                        st.json(json.load(f))
        else:
            st.warning("No receipts found in this folder.")
            

        st.markdown("---")
        st.subheader("🤖 Travel Reimbursement Approval Agent")
        
        if st.button("🚀 Run Policy Check & Verify Receipts", type="primary", disabled=not gemini_api_key):
            
            # Show a loading spinner while the LLM thinks
            with st.spinner(f"Agent is analyzing {selected_claim_id}... Connecting to MCP Server..."):
                try:
                    # Save the key to the environment
                    os.environ["GEMINI_API_KEY"] = gemini_api_key
                    
                    # 1. Import your agent function (adjust the name if yours is different)
                    from src.agent import run_compliance_check_sync
                    
                    final_report = run_compliance_check_sync(selected_claim_id)
                    
                    st.success("Audit Complete!")
                    st.markdown(final_report)
                    
                    st.success("Agent Execution Completed Successfully!")
                    
                    
                except Exception as e:
                    st.error(f"Agent encountered an error: {e}")
    else:
        st.sidebar.error(f"Missing claim.json inside {selected_claim_id}")