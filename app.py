import streamlit as st
import os
from dotenv import load_dotenv

from moviepy import VideoFileClip, concatenate_videoclips
from moviepy import vfx

from pipeline import Coordinator, ProductInfo, CharacterInfo, AdFormat
from pipeline.cost_tracker import get_tracker, reset_tracker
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
optional_vars = ["ELEVENLABS_API_KEY", "SYNC_API_KEY"]
missing_optional = [var for var in optional_vars if not os.getenv(var)]
if missing_optional:
    st.warning(f"Optional API keys not found: {', '.join(missing_optional)}. Some features may not work.")

with st.form("config"):
    st.subheader("Video Configuration")
    
    # Language selection
    language = st.selectbox(
        "Language",
        options=["English", "Hindi"],
        index=0,
        help="Choose the language for the video ad narration and text"
    )
    
    # Ad format selection
    ad_format_choice = st.radio(
        "Ad Format",
        options=["Horizontal (16:9) - Desktop/TV", "Vertical (9:16) - Mobile/Social Media"],
        index=0,
        help="Choose the format based on where you'll use the ad"
    )
    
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
        "Character Description (Optional if image provided)", 
        placeholder="e.g., Confident woman in her 30s, professional attire",
        help="Describe the person who will appear in the video. Optional if you upload a character image."
    )
    
    # Optional image uploads
    col1, col2 = st.columns(2)
    with col1:
        character_image = st.file_uploader(
            "Character Image (Optional)", 
            type=["jpg", "jpeg", "png"],
            help="Upload an image of the character for more accurate generation"
        )
    with col2:
        product_image = st.file_uploader(
            "Product Image (Optional)", 
            type=["jpg", "jpeg", "png"],
            help="Upload an image of the product for more accurate generation"
        )
    
    submitted = st.form_submit_button("🎬 Generate Video Ad", type="primary")

if submitted and product_type and (character or character_image):
    # Reset cost tracker for new generation
    reset_tracker()
    cost_tracker = get_tracker()
    
    character_image_path = None
    product_image_path = None
    try:
        # Determine ad format
        ad_format = AdFormat.VERTICAL if "Vertical" in ad_format_choice else AdFormat.HORIZONTAL
        
        # Handle uploaded images
        if character_image:
            # Save character image to temp file
            import tempfile
            char_temp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
            char_temp.write(character_image.read())
            char_temp.close()
            character_image_path = char_temp.name
            st.success("✅ Character image uploaded")
        
        if product_image:
            # Save product image to temp file
            prod_temp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
            prod_temp.write(product_image.read())
            prod_temp.close()
            product_image_path = prod_temp.name
            st.success("✅ Product image uploaded")
        
        # Initialize coordinator and create product/character info
        with st.spinner("Initializing AI coordinator..."):
            coord = Coordinator(language=language.lower())
            product = ProductInfo(product_type, brand, audience, product_image_path, ad_format)
            # Use character description or fallback to "person" if only image provided
            char_description = character if character.strip() else "person in image"
            char = CharacterInfo(char_description, character_image_path=character_image_path)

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
                st.write(f"*Voice:* {shot.voice_settings.get('tone', 'N/A')} ({shot.voice_settings.get('voice_id', 'N/A')})")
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
                        continue  # Continue with next shot
                    
                    # Add debug logging
                    print(f"\n=== Generating Shot {idx}: {shot_name} ===")
                    print(f"Content: {shot.content}")
                    print(f"Voice ID: {shot.voice_settings.get('voice_id')}")
                    
                    path = factory(shot, product, char)
                    print(f"Shot {idx} result path: {path}")
                    
                    if path and os.path.exists(path):
                        print(f"✓ Shot {idx} file exists: {path}")
                        try:
                            clip = VideoFileClip(path)
                            
                            # Validate clip has valid duration
                            if clip.duration <= 0:
                                st.error(f"❌ Invalid clip duration for shot {idx}: {clip.duration}")
                                failed_shots.append(idx)
                                clip.close()
                                continue
                            
                            # Validate audio if present
                            if clip.audio is not None:
                                try:
                                    # Try to get a frame from the audio to validate it's not corrupted
                                    test_frame = clip.audio.get_frame(0)
                                    if test_frame is None or len(test_frame) == 0:
                                        st.warning(f"⚠️ Audio validation failed for shot {idx}, removing audio")
                                        clip = clip.without_audio()
                                except Exception as audio_e:
                                    st.warning(f"⚠️ Audio issue detected for shot {idx}: {audio_e}, removing audio")
                                    clip = clip.without_audio()
                            
                            # Ensure clip is exactly 5 seconds
                            if clip.duration > 5:
                                clip = clip.subclipped(0, 5)
                                st.warning(f"⚠️ Shot {idx} is longer than 5s ({clip.duration:.1f}s), trimming to 5s")
                            elif clip.duration < 5:
                                # Don't loop short clips - just use them as-is
                                st.warning(f"⚠️ Shot {idx} is short ({clip.duration:.1f}s), using as-is without looping")
                                # No extension - keep original duration
                            
                            # Final validation - allow any duration now (no more 5-second requirement)
                            if clip.duration <= 0:
                                st.error(f"❌ Invalid clip duration for shot {idx}: {clip.duration}s")
                                failed_shots.append(idx)
                                clip.close()
                                continue
                                
                            clips.append(clip)
                            st.success(f"✅ Shot {idx} completed")
                        except Exception as e:
                            st.error(f"❌ Error processing video file for shot {idx}: {e}")
                            print(f"Video processing error details: {e}")
                            traceback.print_exc()
                            failed_shots.append(idx)
                            continue
                    else:
                        error_msg = f"Shot {idx} failed: path={'None' if not path else 'exists but not readable'}"
                        st.error(f"❌ {error_msg}")
                        print(f"ERROR: {error_msg}")
                        if path:
                            print(f"Path value: {path}, exists: {os.path.exists(path)}")
                        failed_shots.append(idx)
                        continue  # Continue with next shot
                except Exception as e:
                    st.error(f"❌ Error generating shot {idx}: {e}")
                    print(f"ERROR generating shot {idx}: {e}")
                    failed_shots.append(idx)
                    traceback.print_exc()
                    continue  # Continue with next shot

        # Show generation summary
        if failed_shots:
            st.warning(f"⚠️ {len(failed_shots)} shot(s) failed: {failed_shots}")
        
        if clips:
            st.success(f"🎉 Successfully generated {len(clips)} out of {len(shots)} shots")
            
            if len(clips) == 1:
                # Show single successful clip
                with st.spinner("🎞️ Processing video..."):
                    try:
                        single_clip = clips[0]
                        
                        # Validate clip before writing (allow any positive duration)
                        if single_clip.duration <= 0:
                            raise ValueError(f"Invalid clip duration: {single_clip.duration}s")
                        
                        # Create temporary file for the video
                        output_path = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False).name
                        
                        # Write video file with robust settings
                        try:
                            single_clip.write_videofile(
                                output_path, 
                                codec="libx264", 
                                audio_codec="aac",
                                logger=None,
                                fps=24,
                                threads=1,  # Use single thread to avoid issues
                                preset="veryslow"  # Highest quality (slower encoding)
                            )
                        except Exception as write_e:
                            st.warning(f"⚠️ Standard write failed: {write_e}, trying fallback...")
                            # Fallback: try without audio if audio is causing issues
                            if single_clip.audio is not None:
                                single_clip_no_audio = single_clip.without_audio()
                                single_clip_no_audio.write_videofile(
                                    output_path,
                                    codec="libx264",
                                    logger=None,
                                    fps=24,
                                    threads=1
                                )
                                single_clip_no_audio.close()
                            else:
                                raise write_e
                        
                        # Display the video
                        st.success("🎬 Video generation completed!")
                        st.video(output_path)
                        
                        # Display cost summary
                        st.subheader("💰 Cost Summary")
                        cost_summary = cost_tracker.get_summary()
                        st.code(cost_summary, language="text")
                        
                        # Download button
                        with open(output_path, "rb") as f:
                            st.download_button(
                                "📥 Download MP4",
                                f.read(),
                                file_name=f"{product_type.replace(' ', '_')}_ad.mp4",
                                mime="video/mp4"
                            )
                        
                        # Clean up
                        single_clip.close()
                        
                    except Exception as e:
                        st.error(f"❌ Error processing video: {e}")
                        traceback.print_exc()
            else:
                # Combine multiple clips
                with st.spinner("🎞️ Combining clips into final video..."):
                    try:
                        final_video = concatenate_videoclips(clips, method="compose")
                        
                        # Validate combined video (allow any reasonable duration)
                        if final_video.duration <= 0:
                            st.warning(f"⚠️ Combined video has invalid duration: {final_video.duration:.1f}s")
                        else:
                            st.info(f"📊 Final video duration: {final_video.duration:.1f}s ({len(clips)} shots)")
                        
                        # Create temporary file for the final video
                        output_path = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False).name
                        
                        # Write video file with robust settings
                        try:
                            final_video.write_videofile(
                                output_path, 
                                codec="libx264", 
                                audio_codec="aac",
                                logger=None,
                                fps=24,
                                threads=1,  # Use single thread to avoid issues
                                preset="veryslow"  # Highest quality (slower encoding)
                            )
                        except Exception as write_e:
                            st.warning(f"⚠️ Standard write failed: {write_e}, trying fallback...")
                            # Fallback: try without audio if audio is causing issues
                            if final_video.audio is not None:
                                final_video_no_audio = final_video.without_audio()
                                final_video_no_audio.write_videofile(
                                    output_path,
                                    codec="libx264",
                                    logger=None,
                                    fps=24,
                                    threads=1
                                )
                                final_video_no_audio.close()
                            else:
                                raise write_e
                        
                        # Display the video
                        st.success("🎬 Video generation completed!")
                        st.video(output_path)
                        
                        # Display cost summary
                        st.subheader("💰 Cost Summary")
                        cost_summary = cost_tracker.get_summary()
                        st.code(cost_summary, language="text")
                        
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
        
    finally:
        # Clean up uploaded images
        if character_image_path and os.path.exists(character_image_path):
            try:
                os.remove(character_image_path)
            except OSError:
                pass
        if product_image_path and os.path.exists(product_image_path):
            try:
                os.remove(product_image_path)
            except OSError:
                pass
        
elif submitted:
    if not product_type:
        st.error("Please enter a product type")
    if not character:
        st.error("Please enter a character description")