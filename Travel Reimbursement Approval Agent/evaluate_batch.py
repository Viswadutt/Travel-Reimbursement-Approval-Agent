import os
import time
import logging
from dotenv import load_dotenv

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

load_dotenv()

from src.agent import run_compliance_check_sync


def run_batch_evaluation(max_claims: int = None, delay_between_claims: float = 15.0):
    """
    Run batch evaluation of claims with rate limit handling.
    """
    print("\n" + "="*80)
    print("🚀 STARTING BATCH EVALUATION OF CLAIMS")
    print("="*80)
    print(f"Max claims to process: {max_claims if max_claims else 'All'}")
    print(f"Delay between claims: {delay_between_claims}s")
    print("="*80 + "\n")
    
    claims_dir = os.path.join(os.getcwd(), "claims")
    if not os.path.exists(claims_dir):
        print("❌ Error: 'claims' directory not found.")
        return

    # Find all the claim folders 
    claim_folders = sorted([f for f in os.listdir(claims_dir) if os.path.isdir(os.path.join(claims_dir, f))])
    
    if not claim_folders:
        print("⚠️ No claim folders found inside the 'claims' directory.")
        return
    
    # Limit claims if specified
    if max_claims:
        claim_folders = claim_folders[:max_claims]
    
    total_claims = len(claim_folders)
    successful = 0
    failed = 0
    
    print(f"Found {total_claims} claim(s) to process\n")
    
    for idx, claim_id in enumerate(claim_folders, 1):
        try:
            print(f"\n[{idx}/{total_claims}] Processing Claim: {claim_id}")
            print("-" * 80)
            
            # Run the multi-agent pipeline
            report = run_compliance_check_sync(claim_id)
            
            if report and "Error" not in report:
                print(report)
                successful += 1
                print("-" * 80)
            else:
                print(f"⚠️ Warning: Claim {claim_id} returned an error or empty response")
                print(report if report else "No response received")
                failed += 1
                print("-" * 80)
            
            # Add delay between claims to avoid rate limiting
            if idx < total_claims:  
                print(f"\n⏳ Waiting {delay_between_claims}s before next claim...")
                time.sleep(delay_between_claims)
        
        except KeyboardInterrupt:
            print(f"\n\n⚠️ BATCH EVALUATION INTERRUPTED BY USER")
            print(f"Processed: {idx-1}/{total_claims} claims")
            break
        
        except Exception as e:
            error_msg = str(e)
            if "429" in error_msg or "RESOURCE_EXHAUSTED" in error_msg or "quota" in error_msg.lower():
                print(f"\n❌ RATE LIMIT EXCEEDED for claim {claim_id}")
                print(f"Error: {error_msg[:200]}...")
                print(f"\n⏸️  Pausing batch evaluation to respect rate limits.")
                print(f"Please wait a few minutes and run the script again.")
                failed += 1
                break  # Stop processing to avoid more rate limit errors
            else:
                print(f"❌ Error processing claim {claim_id}: {error_msg[:200]}")
                failed += 1
                print("-" * 80)
    
    # Print summary
    print(f"\n\n" + "="*80)
    print("📊 BATCH EVALUATION SUMMARY")
    print("="*80)
    print(f"Total Claims Processed: {successful + failed}/{total_claims}")
    print(f"✅ Successful: {successful}")
    print(f"❌ Failed: {failed}")
    print("="*80 + "\n")


if __name__ == "__main__":
    # Check for API key
    if not os.environ.get("GEMINI_API_KEY"):
        print("❌ WARNING: GEMINI_API_KEY is not set! Make sure your .env file is saved correctly in the same folder.")
    else:
        run_batch_evaluation(max_claims=None, delay_between_claims=15.0)
        
