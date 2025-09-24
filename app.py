import streamlit as st
import os
from dotenv import load_dotenv
try:
    from moviepy import VideoFileClip, concatenate_videoclips
except ImportError:
    # Fallback for different MoviePy versions
    from moviepy import VideoFileClip, concatenate_videoclips
from pipeline import Coordinator, ProductInfo, CharacterInfo
import tempfile
import traceback

load_dotenv()

st.set_page_config(page_title="AI Video Ad Generator", layout="centered")
st.title("🎬 20-Second AI Video Ad Generator")

# Check for required environment variables
required_vars = ["GEMINI_API_KEY", "REPLICATE_API_TOKEN"]
missing_vars = [var for var in required_vars if not os.getenv(var)]

if missing_vars:
    st.error(f"Missing required environment variables: {', '.join(missing_vars)}")
    st.info("Please set up your API keys in a .env file before using this application.")
    st.stop()

# Optional API keys warnings
optional_vars = ["ELEVENLABS_API_KEY", "LIPSYNC_API_KEY"]
missing_optional = [var for var in optional_vars if not os.getenv(var)]
if missing_optional:
    st.warning(f"Optional API keys not found: {', '.join(missing_optional)}. Some features may not work.")

with st.form("config"):
    st.subheader("Video Configuration")
    
    product_type = st.text_input(
        "Product Type", 
        placeholder="e.g., shampoo, smartphone, skincare cream",
        help="What product is this ad for?"
    )
    
    brand = st.text_area(
        "Brand Message", 
        placeholder="e.g., Natural ingredients for healthy hair",
        help="Key message about your brand/product"
    )
    
    audience = st.text_input(
        "Target Audience", 
        value="Young professionals", 
        help="Who is this ad targeting?"
    )
    
    character = st.text_area(
        "Character Description", 
        placeholder="e.g., Confident woman in her 30s, professional attire",
        help="Describe the person who will appear in the video"
    )
    
    submitted = st.form_submit_button("🎬 Generate Video Ad", type="primary")

if submitted and product_type and character:
    try:
        # Initialize coordinator and create product/character info
        with st.spinner("Initializing AI coordinator..."):
            coord = Coordinator()
            product = ProductInfo(product_type, brand, audience)
            char = CharacterInfo(character)

        # Generate storyboard
        with st.spinner("🎯 Creating storyboard..."):
            shots = coord.storyboard(product, char)
        
        st.success(f"✅ Storyboard created with {len(shots)} shots")
        
        # Display storyboard summary
        with st.expander("📋 View Storyboard", expanded=True):
            for i, shot in enumerate(shots, 1):
                st.write(f"**Shot {i}:** {shot.shot_type.value}")
                st.write(f"*Content:* {shot.content}")
                st.write(f"*Visual:* {shot.visual_settings.get('description', 'N/A')}")
                st.divider()

        # Generate video clips
        clips = []
        failed_shots = []
        
        from pipeline.shot_factory import (
            LipSyncShot, ProductNarrationShot, TextOverlayShot,
            AvatarInteractionShot, UgcpipShot,
        )
        
        factory_map = {
            "lip_sync_avatar": LipSyncShot(),
            "product_narration": ProductNarrationShot(),
            "text_overlay": TextOverlayShot(),
            "avatar_interaction": AvatarInteractionShot(),
            "ugc_pip": UgcpipShot(),
        }

        for idx, shot in enumerate(shots, 1):
            shot_name = shot.shot_type.value
            with st.spinner(f"🎬 Generating Shot {idx}: {shot_name}..."):
                try:
                    factory = factory_map.get(shot_name)
                    if not factory:
                        st.error(f"Unknown shot type: {shot_name}")
                        failed_shots.append(idx)
                        continue
                        
                    path = factory(shot, product, char)
                    
                    if path and os.path.exists(path):
                        try:
                            clip = VideoFileClip(path)
                            # Ensure clip is exactly 5 seconds
                            if clip.duration > 5:
                                clip = clip.subclip(0, 5)
                            elif clip.duration < 5:
                                # Loop the clip if it's shorter than 5 seconds
                                clip = clip.loop(duration=5)
                            clips.append(clip)
                            st.success(f"✅ Shot {idx} completed")
                        except Exception as e:
                            st.error(f"❌ Error processing video file for shot {idx}: {e}")
                            failed_shots.append(idx)
                    else:
                        st.error(f"❌ Shot {idx} failed to generate")
                        failed_shots.append(idx)
                        
                except Exception as e:
                    st.error(f"❌ Error generating shot {idx}: {e}")
                    failed_shots.append(idx)
                    traceback.print_exc()

        # Show generation summary
        if failed_shots:
            st.warning(f"⚠️ {len(failed_shots)} shot(s) failed: {failed_shots}")
        
        if clips:
            st.success(f"🎉 Successfully generated {len(clips)} out of {len(shots)} shots")
            
            # Combine clips
            with st.spinner("🎞️ Combining clips into final video..."):
                try:
                    final_video = concatenate_videoclips(clips, method="compose")
                    
                    # Create temporary file for the final video
                    output_path = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False).name
                    
                    # Write video file
                    final_video.write_videofile(
                        output_path, 
                        codec="libx264", 
                        audio_codec="aac", 
                        logger=None,
                        verbose=False,
                        fps=24
                    )
                    
                    # Display the video
                    st.success("🎬 Video generation completed!")
                    st.video(output_path)
                    
                    # Download button
                    with open(output_path, "rb") as f:
                        st.download_button(
                            "📥 Download MP4",
                            f.read(),
                            file_name=f"{product_type.replace(' ', '_')}_ad.mp4",
                            mime="video/mp4"
                        )
                    
                    # Clean up clips
                    for clip in clips:
                        clip.close()
                    final_video.close()
                    
                except Exception as e:
                    st.error(f"❌ Error combining videos: {e}")
                    traceback.print_exc()
        else:
            st.error("❌ No video clips were successfully generated. Please check your API keys and try again.")
            
    except Exception as e:
        st.error(f"❌ An error occurred: {e}")
        traceback.print_exc()
        
elif submitted:
    if not product_type:
        st.error("Please enter a product type")
    if not character:
        st.error("Please enter a character description")