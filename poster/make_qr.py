"""Writes the poster's two QR codes as SVG files next to this script.

Needs the qrcode package (pip install qrcode). Run once; the SVGs are what the poster uses.
Error correction level Q survives about 25% damage, which covers glare and a crease.
"""
from pathlib import Path

import qrcode
import qrcode.image.svg

HERE = Path(__file__).resolve().parent
CODES = {
    "qr_github.svg": "https://github.com/jchen208208/claim-verification-agentic-pipeline",
    "qr_linkedin.svg": "https://www.linkedin.com/in/jayden-chen-81b50a39b",
}

for name, url in CODES.items():
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_Q, border=0)
    qr.add_data(url)
    qr.make(fit=True)
    qr.make_image(image_factory=qrcode.image.svg.SvgPathImage).save(HERE / name)
    print(f"{name}: version {qr.version}, {qr.modules_count} modules, {url}")
