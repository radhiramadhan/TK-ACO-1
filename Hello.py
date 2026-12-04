# """
# pdf_toolkit.py - Kumpulan fungsi pypdf: merge, split, ekstrak halaman, rotasi,
# watermark, kunci/buka kunci, metadata, kompres.

# Instalasi:
#     pip install pypdf reportlab      # reportlab hanya untuk watermark teks

# Pakai sebagai library:
#     from pdf_toolkit import merge_pdfs
#     merge_pdfs(["a.pdf", "b.pdf"], "gabungan.pdf")

# Pakai lewat terminal:
#     python pdf_toolkit.py merge a.pdf b.pdf -o gabungan.pdf
#     python pdf_toolkit.py split input.pdf -d hasil/
#     python pdf_toolkit.py split input.pdf -d hasil/ --ranges 1-3 4-6
#     python pdf_toolkit.py extract input.pdf 1-3,5 -o potongan.pdf
#     python pdf_toolkit.py rotate input.pdf 90 -o putar.pdf --pages 1,2
#     python pdf_toolkit.py watermark input.pdf -o wm.pdf --text "RAHASIA"
#     python pdf_toolkit.py watermark input.pdf -o wm.pdf --pdf stempel.pdf
#     python pdf_toolkit.py encrypt input.pdf -o terkunci.pdf --password rahasia123
#     python pdf_toolkit.py decrypt terkunci.pdf -o terbuka.pdf --password rahasia123
#     python pdf_toolkit.py info input.pdf
#     python pdf_toolkit.py compress input.pdf -o kecil.pdf
# """

# import argparse
# import io
# from pathlib import Path

# from pypdf import PdfReader, PdfWriter


# # ---------------------------------------------------------------- helper ----
# def parse_pages(spec: str, total: int) -> list[int]:
#     """Ubah '1-3,5,8-' jadi daftar index 0-based. Nomor halaman mulai dari 1."""
#     result = []
#     for part in spec.split(","):
#         part = part.strip()
#         if not part:
#             continue
#         if "-" in part:
#             start, end = part.split("-", 1)
#             start = int(start) if start else 1
#             end = int(end) if end else total
#         else:
#             start = end = int(part)
#         if start < 1 or end > total or start > end:
#             raise ValueError(f"Rentang halaman '{part}' tidak valid (total {total} halaman)")
#         result.extend(range(start - 1, end))
#     return result


# def open_reader(path, password: str | None = None) -> PdfReader:
#     reader = PdfReader(str(path))
#     if reader.is_encrypted:
#         if password is None or not reader.decrypt(password):
#             raise ValueError(f"'{path}' terkunci, password salah atau belum diberikan")
#     return reader


# def save(writer: PdfWriter, output) -> str:
#     output = Path(output)
#     output.parent.mkdir(parents=True, exist_ok=True)
#     with open(output, "wb") as f:
#         writer.write(f)
#     return str(output)


# # ----------------------------------------------------------------- merge ----
# def merge_pdfs(inputs: list[str], output: str, add_bookmarks: bool = True) -> str:
#     """Gabungkan beberapa PDF. Tiap file jadi satu bookmark (opsional)."""
#     writer = PdfWriter()
#     for path in inputs:
#         reader = open_reader(path)
#         start = len(writer.pages)
#         for page in reader.pages:
#             writer.add_page(page)
#         if add_bookmarks:
#             writer.add_outline_item(Path(path).stem, start)
#     return save(writer, output)


# # ----------------------------------------------------------------- split ----
# def split_each_page(input_pdf: str, out_dir: str, password: str | None = None) -> list[str]:
#     """Pecah jadi 1 file per halaman: halaman_001.pdf, halaman_002.pdf, ..."""
#     reader = open_reader(input_pdf, password)
#     files = []
#     for i, page in enumerate(reader.pages, start=1):
#         writer = PdfWriter()
#         writer.add_page(page)
#         files.append(save(writer, Path(out_dir) / f"halaman_{i:03d}.pdf"))
#     return files


# def split_by_ranges(input_pdf: str, out_dir: str, ranges: list[str],
#                     password: str | None = None) -> list[str]:
#     """Pecah berdasarkan rentang, mis. ['1-3', '4-6', '7-'] -> 3 file."""
#     reader = open_reader(input_pdf, password)
#     files = []
#     for r in ranges:
#         writer = PdfWriter()
#         for idx in parse_pages(r, len(reader.pages)):
#             writer.add_page(reader.pages[idx])
#         files.append(save(writer, Path(out_dir) / f"bagian_{r.replace('-', '_')}.pdf"))
#     return files


# def extract_pages(input_pdf: str, output: str, pages: str,
#                   password: str | None = None) -> str:
#     """Ambil halaman tertentu, mis. pages='1-3,5,8-'."""
#     reader = open_reader(input_pdf, password)
#     writer = PdfWriter()
#     for idx in parse_pages(pages, len(reader.pages)):
#         writer.add_page(reader.pages[idx])
#     return save(writer, output)


# # ---------------------------------------------------------------- rotate ----
# def rotate_pdf(input_pdf: str, output: str, angle: int = 90,
#                pages: str | None = None, password: str | None = None) -> str:
#     """Putar halaman searah jarum jam (90/180/270). pages=None -> semua halaman."""
#     reader = open_reader(input_pdf, password)
#     targets = set(parse_pages(pages, len(reader.pages))) if pages else None
#     writer = PdfWriter()
#     for i, page in enumerate(reader.pages):
#         if targets is None or i in targets:
#             page.rotate(angle)
#         writer.add_page(page)
#     return save(writer, output)


# # ------------------------------------------------------------- watermark ----
# def _make_text_watermark(text: str, width: float, height: float,
#                          font_size: int = 60, opacity: float = 0.2, angle: int = 45):
#     """Buat 1 halaman PDF berisi teks diagonal transparan (butuh reportlab)."""
#     from reportlab.pdfgen import canvas

#     buf = io.BytesIO()
#     c = canvas.Canvas(buf, pagesize=(width, height))
#     c.setFillColorRGB(0.5, 0.5, 0.5)
#     c.setFillAlpha(opacity)
#     c.setFont("Helvetica-Bold", font_size)
#     c.translate(width / 2, height / 2)
#     c.rotate(angle)
#     c.drawCentredString(0, 0, text)
#     c.save()
#     buf.seek(0)
#     return PdfReader(buf).pages[0]


# def watermark_pdf(input_pdf: str, output: str, text: str | None = None,
#                   watermark_pdf_path: str | None = None, font_size: int = 60,
#                   opacity: float = 0.2, over: bool = True,
#                   password: str | None = None) -> str:
#     """
#     Beri watermark teks (text=...) ATAU dari PDF lain (watermark_pdf_path=...).
#     over=True  -> watermark di atas konten
#     over=False -> watermark di belakang konten
#     """
#     if not text and not watermark_pdf_path:
#         raise ValueError("Isi salah satu: text atau watermark_pdf_path")

#     reader = open_reader(input_pdf, password)
#     stamp_page = PdfReader(watermark_pdf_path).pages[0] if watermark_pdf_path else None
#     writer = PdfWriter()

#     for page in reader.pages:
#         w, h = float(page.mediabox.width), float(page.mediabox.height)
#         stamp = stamp_page or _make_text_watermark(text, w, h, font_size, opacity)
#         if over:
#             page.merge_page(stamp)
#             writer.add_page(page)
#         else:
#             # taruh stamp sebagai dasar, lalu tumpuk halaman asli di atasnya
#             writer.add_page(stamp)
#             base = writer.pages[-1]
#             base.merge_page(page)
#     return save(writer, output)


# # ------------------------------------------------------ kunci / buka kunci --
# def encrypt_pdf(input_pdf: str, output: str, user_password: str,
#                 owner_password: str | None = None, allow_print: bool = True,
#                 allow_copy: bool = False) -> str:
#     """
#     user_password  : password untuk MEMBUKA file
#     owner_password : password pemilik (default = user_password)
#     Enkripsi AES-256. allow_print / allow_copy mengatur izin saat file dibuka.
#     """
#     from pypdf.constants import UserAccessPermissions as P

#     reader = open_reader(input_pdf)
#     writer = PdfWriter(clone_from=reader)

#     perms = P(0)
#     if allow_print:
#         perms |= P.PRINT | P.PRINT_TO_REPRESENTATION
#     if allow_copy:
#         perms |= P.EXTRACT | P.EXTRACT_TEXT_AND_GRAPHICS

#     writer.encrypt(user_password=user_password,
#                    owner_password=owner_password or user_password,
#                    permissions_flag=perms, algorithm="AES-256")
#     return save(writer, output)


# def decrypt_pdf(input_pdf: str, output: str, password: str) -> str:
#     """Hapus password dari PDF (kamu harus tahu passwordnya)."""
#     reader = open_reader(input_pdf, password)
#     writer = PdfWriter(clone_from=reader)
#     return save(writer, output)


# # -------------------------------------------------------- metadata, kompres -
# def get_info(input_pdf: str, password: str | None = None) -> dict:
#     reader = open_reader(input_pdf, password)
#     meta = reader.metadata or {}
#     return {
#         "halaman": len(reader.pages),
#         "judul": meta.get("/Title"),
#         "penulis": meta.get("/Author"),
#         "pembuat": meta.get("/Creator"),
#         "ukuran_halaman_1": (float(reader.pages[0].mediabox.width),
#                              float(reader.pages[0].mediabox.height)),
#         "terenkripsi": reader.is_encrypted,
#     }


# def set_metadata(input_pdf: str, output: str, **meta) -> str:
#     """Contoh: set_metadata('a.pdf','b.pdf', title='Laporan', author='Radhi')"""
#     reader = open_reader(input_pdf)
#     writer = PdfWriter(clone_from=reader)
#     writer.add_metadata({f"/{k.capitalize()}": v for k, v in meta.items()})
#     return save(writer, output)


# def compress_pdf(input_pdf: str, output: str, password: str | None = None) -> str:
#     """Kompres lossless: kompres content stream + hapus objek duplikat."""
#     reader = open_reader(input_pdf, password)
#     writer = PdfWriter(clone_from=reader)
#     for page in writer.pages:
#         page.compress_content_streams()
#     writer.compress_identical_objects(remove_identicals=True, remove_orphans=True)
#     return save(writer, output)


# # ------------------------------------------------------------------- CLI ----
# def main():
#     p = argparse.ArgumentParser(description="Toolkit PDF berbasis pypdf")
#     sub = p.add_subparsers(dest="cmd", required=True)

#     s = sub.add_parser("merge");   s.add_argument("inputs", nargs="+"); s.add_argument("-o", required=True)
#     s = sub.add_parser("split");   s.add_argument("input"); s.add_argument("-d", default="hasil_split")
#     s.add_argument("--ranges", nargs="*")
#     s = sub.add_parser("extract"); s.add_argument("input"); s.add_argument("pages"); s.add_argument("-o", required=True)
#     s = sub.add_parser("rotate");  s.add_argument("input"); s.add_argument("angle", type=int)
#     s.add_argument("-o", required=True); s.add_argument("--pages")
#     s = sub.add_parser("watermark"); s.add_argument("input"); s.add_argument("-o", required=True)
#     s.add_argument("--text"); s.add_argument("--pdf"); s.add_argument("--behind", action="store_true")
#     s = sub.add_parser("encrypt"); s.add_argument("input"); s.add_argument("-o", required=True)
#     s.add_argument("--password", required=True); s.add_argument("--owner")
#     s = sub.add_parser("decrypt"); s.add_argument("input"); s.add_argument("-o", required=True)
#     s.add_argument("--password", required=True)
#     s = sub.add_parser("info");    s.add_argument("input"); s.add_argument("--password")
#     s = sub.add_parser("compress"); s.add_argument("input"); s.add_argument("-o", required=True)

#     a = p.parse_args()

#     if a.cmd == "merge":
#         print("OK:", merge_pdfs(a.inputs, a.o))
#     elif a.cmd == "split":
#         files = split_by_ranges(a.input, a.d, a.ranges) if a.ranges else split_each_page(a.input, a.d)
#         print(f"OK: {len(files)} file di {a.d}/")
#     elif a.cmd == "extract":
#         print("OK:", extract_pages(a.input, a.o, a.pages))
#     elif a.cmd == "rotate":
#         print("OK:", rotate_pdf(a.input, a.o, a.angle, a.pages))
#     elif a.cmd == "watermark":
#         print("OK:", watermark_pdf(a.input, a.o, text=a.text,
#                                    watermark_pdf_path=a.pdf, over=not a.behind))
#     elif a.cmd == "encrypt":
#         print("OK:", encrypt_pdf(a.input, a.o, a.password, a.owner))
#     elif a.cmd == "decrypt":
#         print("OK:", decrypt_pdf(a.input, a.o, a.password))
#     elif a.cmd == "info":
#         for k, v in get_info(a.input, a.password).items():
#             print(f"{k}: {v}")
#     elif a.cmd == "compress":
#         print("OK:", compress_pdf(a.input, a.o))


# if __name__ == "__main__":
#     main()