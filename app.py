import streamlit as st, os, dotenv
from moviepy import editor as mpy
from pipeline import Coordinator, ProductInfo, CharacterInfo

dotenv.load_dotenv()

st.set_page_config(page_title="AI Video Ad", layout="centered")
st.title("🎬 20-sec AI Video Ad")

with st.form("config"):
    product_type = st.text_input("Product type", placeholder="shampoo")
    brand = st.text_area("Brand message", placeholder="Natural care")
    audience = st.text_input("Target audience", value="Indian consumers")
    character = st.text_area("Character", placeholder="Confident woman, 30s")
    submitted = st.form_submit_button("Generate", type="primary")

if submitted and product_type and character:
    coord = Coordinator()
    product = ProductInfo(product_type, brand, audience)
    char = CharacterInfo(character)

    with st.spinner("Storyboard…"):
        shots = coord.storyboard(product, char)
    st.write("Storyboard:", [s.shot_type.value for s in shots])

    clips = []
    for idx, shot in enumerate(shots, 1):
        with st.spinner(f"Shot {idx}   {shot.shot_type.value}"):
            from pipeline.shot_factory import (
                LipSyncShot, ProductNarrationShot, TextOverlayShot,
                AvatarInteractionShot, UgcpipShot,
            )
            factory = {
                "lip_sync_avatar": LipSyncShot(),
                "product_narration": ProductNarrationShot(),
                "text_overlay": TextOverlayShot(),
                "avatar_interaction": AvatarInteractionShot(),
                "ugc_pip": UgcpipShot(),
            }[shot.shot_type.value]
            path = factory(shot, product, char)
            if path:
                clips.append(mpy.VideoFileClip(path).set_duration(5))

    if clips:
        final = mpy.concatenate_videoclips(clips)
        with st.spinner("Finalising…"):
            from utils.temp_io import temp_path
            with temp_path(".mp4") as tmp:
                final.write_videofile(tmp, codec="libx264", audio_codec="aac", logger=None)
                st.video(tmp)
                with open(tmp, "rb") as f:
                    st.download_button("Download MP4", f, file_name="ad.mp4", mime="video/mp4")