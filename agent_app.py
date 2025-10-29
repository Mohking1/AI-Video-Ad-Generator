"""
Agent-based Video Ad Generator with Streamlit UI

This is the new UI for the autonomous agent system with Gemini planning.
Simpler, more intelligent, and fully autonomous compared to the old pipeline.
"""

import streamlit as st
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
import tempfile
import traceback
from typing import Optional

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from agent.core import Agent
from agent.models import Job, JobStatus

load_dotenv()

# Page config
st.set_page_config(
    page_title="🤖 AI Agent Video Generator",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better UI
st.markdown("""
<style>
    .stAlert {
        padding: 1rem;
        margin: 1rem 0;
    }
    .segment-card {
        background: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
        color: #262730;
    }
    .cost-badge {
        background: #ff4b4b;
        color: white;
        padding: 0.25rem 0.5rem;
        border-radius: 0.25rem;
        font-weight: bold;
    }
    .success-badge {
        background: #00cc00;
        color: white;
        padding: 0.25rem 0.5rem;
        border-radius: 0.25rem;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)

# Title
st.title("🤖 AI Agent Video Ad Generator")
st.caption("Powered by autonomous AI agent with Gemini planning")

# Check API keys
required_vars = {
    "GEMINI_API_KEY": "Gemini (for planning & text adjustment)",
    "REPLICATE_API_TOKEN": "Replicate (for image & video generation)",
    "ELEVENLABS_API_KEY": "ElevenLabs (for text-to-speech)"
}

missing_vars = {var: desc for var, desc in required_vars.items() if not os.getenv(var)}

if missing_vars:
    st.error("⚠️ Missing Required API Keys")
    for var, desc in missing_vars.items():
        st.warning(f"• `{var}` - {desc}")
    st.info("💡 Set these in your `.env` file before continuing.")
    st.stop()

# Sidebar - Configuration
with st.sidebar:
    st.header("⚙️ Configuration")
    
    # Planning options
    st.subheader("🧠 Planning")
    use_gemini = st.checkbox(
        "Use Gemini Planning",
        value=True,
        help="Let Gemini AI create a custom plan for your product. Disable for simple 4-segment default."
    )
    
    if use_gemini:
        temperature = st.slider(
            "Creativity",
            min_value=0.0,
            max_value=1.0,
            value=0.7,
            step=0.1,
            help="Higher = more creative, Lower = more focused"
        )
    
    st.divider()
    
    # Video settings
    st.subheader("🎬 Video Settings")
    target_duration = st.slider(
        "Target Duration (seconds)",
        min_value=15,
        max_value=30,
        value=20,
        step=5,
        help="Total video length (will be rounded to 5-second segments)"
    )
    
    aspect_ratio = st.selectbox(
        "Aspect Ratio",
        options=["16:9", "9:16", "1:1"],
        index=0,
        help="16:9 = Horizontal/YouTube, 9:16 = Vertical/TikTok, 1:1 = Square/Instagram"
    )
    
    language = st.selectbox(
        "Language",
        options=["english", "hindi"],
        index=0,
        help="Language for narration"
    )
    
    st.divider()
    
    # Debug options
    with st.expander("🔧 Advanced"):
        show_logs = st.checkbox("Show detailed logs", value=False)
        show_costs = st.checkbox("Show cost breakdown", value=True)

# Main content
tab1, tab2, tab3 = st.tabs(["📝 Create Ad", "📊 Job Status", "ℹ️ About"])

with tab1:
    st.header("Create New Video Ad")
    
    with st.form("job_form"):
        col1, col2 = st.columns([2, 1])
        
        with col1:
            product_type = st.text_input(
                "Product Type *",
                placeholder="e.g., SmartWatch Pro Fitness Tracker",
                help="What product is this ad for?"
            )
            
            brand_message = st.text_area(
                "Brand Message",
                placeholder="Premium fitness tracking with AI-powered insights",
                help="Key message about your product",
                height=80
            )
            
            audience = st.text_input(
                "Target Audience",
                value="fitness enthusiasts, 25-40 years old",
                help="Who is this ad targeting?"
            )
            
            # Image uploads
            st.write("**Reference Images (Optional)**")
            col_img1, col_img2 = st.columns(2)
            with col_img1:
                product_image = st.file_uploader(
                    "Product Image",
                    type=["jpg", "jpeg", "png"],
                    help="Upload product image for accurate generation",
                    key="product_img"
                )
            with col_img2:
                character_image = st.file_uploader(
                    "Character/Person Image",
                    type=["jpg", "jpeg", "png"],
                    help="Upload character image for lip-sync segments",
                    key="character_img"
                )
            
            # B-roll media uploads
            st.write("**B-Roll Media (Optional)**")
            st.caption("📹 Upload videos or images to be inserted into your ad")
            broll_files = st.file_uploader(
                "B-Roll Assets",
                type=["jpg", "jpeg", "png", "mp4", "mov", "avi"],
                accept_multiple_files=True,
                help="Upload videos/images for B-roll inserts. Gemini will see these and decide how to use them.",
                key="broll_media"
            )
        
        with col2:
            tone = st.selectbox(
                "Tone",
                options=["professional", "casual", "energetic", "luxury", "friendly"],
                index=0,
                help="Overall feel of the ad"
            )
            
            st.info(f"""
            **Estimated Output:**
            - Duration: ~{target_duration}s
            - Segments: {target_duration // 5}
            - Format: {aspect_ratio}
            - Language: {language.title()}
            """)
        
        submitted = st.form_submit_button("🚀 Generate Video", type="primary", use_container_width=True)
    
    if submitted:
        if not product_type:
            st.error("❌ Please enter a product type")
        else:
            # Initialize session state for job tracking
            if 'current_job' not in st.session_state:
                st.session_state.current_job = None
            
            # Save uploaded images to temp files
            product_image_path = None
            character_image_path = None
            broll_asset_paths = []
            
            if product_image:
                with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as tmp:
                    tmp.write(product_image.read())
                    product_image_path = tmp.name
                st.success(f"✅ Product image uploaded: {product_image.name}")
            
            if character_image:
                with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as tmp:
                    tmp.write(character_image.read())
                    character_image_path = tmp.name
                st.success(f"✅ Character image uploaded: {character_image.name}")
            
            # Save B-roll uploads
            if broll_files:
                for broll_file in broll_files:
                    # Determine file extension
                    ext = os.path.splitext(broll_file.name)[1]
                    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
                        tmp.write(broll_file.read())
                        broll_asset_paths.append({
                            'path': tmp.name,
                            'filename': broll_file.name,
                            'type': 'video' if ext.lower() in ['.mp4', '.mov', '.avi'] else 'image'
                        })
                st.success(f"✅ {len(broll_files)} B-roll asset(s) uploaded")
            
            try:
                # Create agent
                with st.spinner("🤖 Initializing AI agent..."):
                    agent = Agent(use_gemini_planner=use_gemini)
                
                st.success("✅ Agent ready")
                
                # Create job (with image paths and B-roll)
                with st.spinner("📋 Creating job..."):
                    job = agent.create_job(
                        product_type=product_type,
                        brand_message=brand_message or None,
                        target_audience=audience,
                        tone=tone,
                        ad_format=aspect_ratio,
                        language=language,
                        product_image_path=product_image_path,
                        character_image_path=character_image_path,
                        broll_assets=broll_asset_paths
                    )
                    st.session_state.current_job = job
                
                st.success(f"✅ Job created: `{job.id}`")
                
                # Planning phase
                st.divider()
                st.subheader("🧠 Planning Phase")
                
                with st.spinner("🎯 Gemini is creating a custom plan..." if use_gemini else "📝 Creating default plan..."):
                    segments = agent.plan_segments(job)
                
                if not segments:
                    st.error("❌ Planning failed. Please check your API keys and try again.")
                    st.stop()
                
                st.success(f"✅ Plan created with {len(segments)} segments")
                
                # Show plan
                with st.expander("📋 View Segment Plan", expanded=True):
                    total_duration = sum(s.desired_duration or 0 for s in segments)
                    st.info(f"**Total planned duration:** {total_duration}s")
                    
                    for i, seg in enumerate(segments, 1):
                        st.markdown(f"""
                        <div class="segment-card">
                            <strong>Segment {i}</strong> - {seg.role.value} ({seg.desired_duration or 0}s)
                            <br/>📝 <em>{seg.text or 'N/A'}</em>
                            <br/>💋 Lip-sync: {'✅ Yes' if seg.requires_lip_sync else '❌ No'} - {seg.lip_sync_reason or 'N/A'}
                        </div>
                        """, unsafe_allow_html=True)
                
                # Execution phase
                st.divider()
                st.subheader("⚙️ Execution Phase")
                
                progress_bar = st.progress(0)
                status_text = st.empty()
                
                execution_log = st.expander("📊 Execution Log", expanded=show_logs)
                
                for idx, segment in enumerate(segments, 1):
                    progress = idx / len(segments)
                    progress_bar.progress(progress)
                    status_text.text(f"Processing segment {idx}/{len(segments)}: {segment.role.value}")
                    
                    with execution_log:
                        st.write(f"**[Segment {idx}]** {segment.role.value} - {segment.desired_duration or 0}s")
                        
                        with st.spinner(f"Executing segment {idx}..."):
                            try:
                                result = agent.execute_segment(job, segment)
                                
                                if result:
                                    st.success(f"✓ Segment {idx} completed")
                                    if show_logs:
                                        st.json({
                                            "segment_id": segment.id,
                                            "tools_used": len(job.history.tool_calls),
                                            "artifacts": len(segment.artifacts)
                                        })
                                else:
                                    st.error(f"✗ Segment {idx} failed")
                            
                            except Exception as e:
                                st.error(f"✗ Error in segment {idx}: {str(e)}")
                                if show_logs:
                                    st.code(traceback.format_exc())
                
                progress_bar.progress(1.0)
                status_text.text("All segments processed!")
                
                # Assembly phase
                st.divider()
                st.subheader("🎞️ Assembly Phase")
                
                with st.spinner("Assembling final video..."):
                    final_path = agent.assemble_video(job)
                
                if final_path and os.path.exists(final_path):
                    st.success("✅ Video generated successfully!")
                    
                    # Show video
                    st.video(final_path)
                    
                    # Cost breakdown
                    if show_costs:
                        with st.expander("💰 Cost Breakdown"):
                            st.metric("Total Cost", f"${job.total_cost:.4f}")
                            st.write(f"**Tool Calls:** {len(job.history.tool_calls)}")
                            st.write(f"**Decisions:** {len(job.history.decisions)}")
                    
                    # Download button
                    with open(final_path, "rb") as f:
                        st.download_button(
                            "📥 Download Video",
                            data=f.read(),
                            file_name=f"{product_type.replace(' ', '_')}_agent_ad.mp4",
                            mime="video/mp4",
                            use_container_width=True
                        )
                    
                    # Job summary
                    st.divider()
                    col1, col2, col3, col4 = st.columns(4)
                    with col1:
                        st.metric("Status", job.status.value.upper())
                    with col2:
                        st.metric("Duration", f"{job.total_duration:.1f}s")
                    with col3:
                        st.metric("Segments", len(segments))
                    with col4:
                        st.metric("Cost", f"${job.total_cost:.4f}")
                
                else:
                    st.error("❌ Video assembly failed")
            
            except Exception as e:
                st.error(f"❌ An error occurred: {str(e)}")
                if show_logs:
                    st.code(traceback.format_exc())

with tab2:
    st.header("Job Status")
    
    if 'current_job' in st.session_state and st.session_state.current_job:
        job = st.session_state.current_job
        
        st.subheader(f"Job: {job.id}")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("**Product:**", job.product_type)
            st.write("**Status:**", job.status.value)
            total_duration = sum(s.desired_duration or 0 for s in job.segments)
            st.write("**Duration:**", f"{total_duration:.1f}s")
            st.write("**Cost:**", f"${job.total_cost:.4f}")
        
        with col2:
            st.write("**Segments:**", len(job.segments))
            st.write("**Tool Calls:**", len(job.tool_results))
            st.write("**Decisions:**", len(job.decisions))
        
        # History
        if st.checkbox("Show execution history"):
            st.subheader("Tool Calls")
            for call in job.tool_results:
                with st.expander(f"{call.tool_name} - Success"):
                    st.write(f"**Cost:** ${call.cost_estimate:.4f}")
                    if call.output_artifact:
                        st.write(f"**Output:** {call.output_artifact.path}")
                    if call.error:
                        st.error(f"**Error:** {call.error}")
            
            st.subheader("Decisions")
            for decision in job.history.decisions:
                st.info(f"**{decision.decision_type}:** {decision.reason}")
    
    else:
        st.info("No active job. Create one in the 'Create Ad' tab.")

with tab3:
    st.header("About AI Agent System")
    
    st.markdown("""
    ## 🤖 How It Works
    
    This is an **autonomous AI agent** that creates video ads with minimal human input.
    
    ### Phase 1: Planning
    - **Gemini AI** analyzes your product and creates a custom segment plan
    - Decides the number of segments (3-6), their types, and content
    - Validates that the plan meets duration and quality constraints
    
    ### Phase 2: Execution  
    - Agent **autonomously decides** which tools to use for each segment
    - Generates images, videos, audio, and combines them
    - Handles errors and retries intelligently
    
    ### Phase 3: Assembly
    - Combines all segments into final video
    - Transcodes to ensure compatibility
    - Delivers ready-to-use MP4 file
    
    ## 🎯 Key Features
    
    - ✅ **Fully Autonomous**: No manual shot configuration needed
    - ✅ **Gemini Planning**: AI creates custom plans for each product
    - ✅ **Cost-Aware**: Tracks and displays costs for transparency
    - ✅ **Error Handling**: Automatically retries and recovers from failures
    - ✅ **Multi-Language**: Supports English and Hindi
    - ✅ **Flexible Duration**: 15-30 seconds in 5-second increments
    
    ## 💡 Tips
    
    - **Product Type**: Be specific (e.g., "SmartWatch Pro" not just "watch")
    - **Brand Message**: Keep it concise and focused
    - **Audience**: Define demographics for better targeting
    - **Tone**: Choose tone that matches your brand
    
    ## 🔑 Required API Keys
    
    Set these in your `.env` file:
    ```
    GEMINI_API_KEY=your_gemini_key
    REPLICATE_API_TOKEN=your_replicate_token
    ELEVENLABS_API_KEY=your_elevenlabs_key
    ```
    
    ## 📊 Cost Estimates
    
    Per 20-second video (4 segments):
    - Planning (Gemini): ~$0.01
    - Images (4x): ~$0.20
    - Videos (4x): ~$0.40
    - Audio (4x): ~$0.004
    - **Total: ~$0.61 per video**
    
    ## 🆚 vs. Old Pipeline
    
    | Feature | Old Pipeline | AI Agent |
    |---------|-------------|----------|
    | Planning | Manual templates | Gemini AI |
    | Flexibility | Fixed 4 shots | 3-6 segments |
    | Configuration | Complex forms | Simple inputs |
    | Intelligence | Rule-based | Autonomous |
    | Cost Tracking | No | Yes |
    | Error Recovery | Manual | Automatic |
    """)

# Footer
st.divider()
st.caption("🤖 Built with Streamlit • Powered by Gemini 2.5 Pro • Agent-based Architecture")
