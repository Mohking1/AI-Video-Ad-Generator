"""
Product Anchor Compositor.
Creates composite anchor images placing product PNGs into character hands / foreground
prior to Image-to-Video generation, ensuring product fidelity.
"""

import os
import tempfile

from PIL import Image, ImageFilter, ImageOps


class ProductAnchorCompositor:
    """Combines product photo with character avatar frame for realistic product placement."""

    def __init__(self):
        pass

    def create_anchor_image(
        self,
        product_image: str | None = None,
        character_image: str | None = None,
        prompt: str = "",
        aspect_ratio: str = "9:16",
        output_dir: str | None = None,
    ) -> str:
        """
        Produce a base anchor image combining the character and the product.
        """
        # Determine canvas size
        if aspect_ratio == "9:16":
            w, h = 720, 1280
        elif aspect_ratio == "1:1":
            w, h = 720, 720
        else:  # 16:9
            w, h = 1280, 720

        out_dir = output_dir or tempfile.gettempdir()
        out_path = os.path.join(out_dir, f"anchor_{os.urandom(4).hex()}.png")

        # Case 1: Both character and product images provided
        if character_image and os.path.exists(character_image) and product_image and os.path.exists(product_image):
            char_img = Image.open(character_image).convert("RGBA")
            prod_img = Image.open(product_image).convert("RGBA")

            # Resize character to canvas
            char_img = ImageOps.fit(char_img, (w, h), Image.Resampling.LANCZOS)

            # Resize product to ~30% of canvas width
            prod_w = int(w * 0.35)
            prod_ratio = prod_w / max(prod_img.width, 1)
            prod_h = int(prod_img.height * prod_ratio)
            prod_img = prod_img.resize((prod_w, prod_h), Image.Resampling.LANCZOS)

            # Composite product in lower right / hand area with subtle shadow
            pos_x = int(w * 0.55)
            pos_y = int(h * 0.55)

            # Add shadow
            shadow = Image.new("RGBA", (prod_w + 20, prod_h + 20), (0, 0, 0, 100))
            shadow = shadow.filter(ImageFilter.GaussianBlur(8))
            char_img.paste(shadow, (pos_x - 10, pos_y - 10), shadow)

            # Paste product
            char_img.paste(prod_img, (pos_x, pos_y), prod_img)
            char_img.convert("RGB").save(out_path, "PNG")
            return out_path

        # Case 2: Only character image provided
        elif character_image and os.path.exists(character_image):
            img = Image.open(character_image).convert("RGB")
            img = ImageOps.fit(img, (w, h), Image.Resampling.LANCZOS)
            img.save(out_path, "PNG")
            return out_path

        # Case 3: Only product image provided
        elif product_image and os.path.exists(product_image):
            prod_img = Image.open(product_image).convert("RGBA")
            canvas = Image.new("RGB", (w, h), (240, 242, 245))
            prod_w = int(w * 0.6)
            prod_ratio = prod_w / max(prod_img.width, 1)
            prod_h = int(prod_img.height * prod_ratio)
            prod_img = prod_img.resize((prod_w, prod_h), Image.Resampling.LANCZOS)

            pos_x = (w - prod_w) // 2
            pos_y = (h - prod_h) // 2
            canvas.paste(prod_img, (pos_x, pos_y), prod_img)
            canvas.save(out_path, "PNG")
            return out_path

        # Case 4: No images provided -> create high-contrast studio placeholder
        else:
            canvas = Image.new("RGB", (w, h), (25, 30, 45))
            canvas.save(out_path, "PNG")
            return out_path
