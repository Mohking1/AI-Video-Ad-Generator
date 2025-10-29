import os, requests, tempfile, time
from typing import Optional

# Import cost tracker
try:
    from ..cost_tracker import get_tracker
    COST_TRACKING_ENABLED = True
except ImportError:
    COST_TRACKING_ENABLED = False
    print("⚠️ Cost tracking not available in lipsync_so")

API_KEY = os.getenv("LIPSYNC_API_KEY")
BASE = "https://api.sync.so/v2"

def lip_sync(image_path: str, audio_path: str) -> Optional[str]:
    """Generate lip-synced video using lipsync.so API."""
    if not API_KEY:
        print("Warning: LIPSYNC_API_KEY not found, skipping lip sync")
        return None
        
    if not os.path.exists(image_path) or not os.path.exists(audio_path):
        print(f"Error: Input files not found - image: {image_path}, audio: {audio_path}")
        return None

    try:
        # Use direct file upload with multipart/form-data
        with open(image_path, 'rb') as video_file, open(audio_path, 'rb') as audio_file:
            files = {
                'video': video_file,
                'audio': audio_file
            }
            data = {
                'model': 'lipsync-2'
            }
            
            resp = requests.post(
                f"{BASE}/generate",
                headers={"x-api-key": API_KEY},
                files=files,
                data=data,
                timeout=300,  # 5 minutes timeout for upload
            )
        
        if resp.status_code != 201:
            print(f"Error creating lip sync job: {resp.status_code} - {resp.text}")
            return None

        job = resp.json()
        job_id = job.get("id")
        if not job_id:
            print("Error: No job ID returned")
            return None

        print(f"Lip sync job created: {job_id}")
        
        # Poll for completion - increased timeout for 3-4 minute generation
        max_attempts = 120  # 10 minutes max (120 * 5 seconds)
        attempts = 0
        
        while attempts < max_attempts:
            time.sleep(5)
            attempts += 1
            
            try:
                resp = requests.get(
                    f"{BASE}/generate/{job_id}",
                    headers={"x-api-key": API_KEY},
                    timeout=60
                )
                
                if resp.status_code == 200:
                    job = resp.json()
                    status = job.get("status")
                    print(f"Job status: {status}")
                    
                    if status == "COMPLETED":
                        output_url = job.get("outputUrl")
                        if output_url:
                            # Download the result
                            resp = requests.get(output_url, timeout=120)
                            if resp.status_code == 200:
                                tmp = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
                                tmp.write(resp.content)
                                tmp.close()
                                
                                # Track cost (assume 5 seconds)
                                if COST_TRACKING_ENABLED:
                                    tracker = get_tracker()
                                    tracker.add_sync_sdk(duration=5.0, pro=False, metadata={"model": "lipsync-2"})
                                
                                return tmp.name
                        print("Error: No output URL in completed job")
                        return None
                    elif status == "FAILED" or status == "REJECTED":
                        error = job.get("error", "Unknown error")
                        error_code = job.get("error_code", "Unknown error code")
                        print(f"Lip sync job failed: {error} (Code: {error_code})")
                        return None
                else:
                    print(f"Error checking job status: {resp.status_code}")
                    
            except Exception as e:
                print(f"Error polling job status: {e}")
                continue
                
        print("Lip sync job timed out after 10 minutes")
        return None
        
    except Exception as e:
        print(f"Error in lip sync generation: {e}")
        return None