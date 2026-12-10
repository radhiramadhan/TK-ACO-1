"""
PDF Tools - Aplikasi terminal untuk mengolah file PDF dengan pypdf.

Fitur:
    merge      -> menggabungkan beberapa PDF menjadi satu
    split      -> memecah PDF menjadi beberapa file
    watermark  -> menambahkan watermark teks atau watermark dari file PDF
    lock       -> mengunci PDF dengan password
    unlock     -> membuka kunci PDF (password harus diketahui)

Cara pakai singkat:
    python pdf_tools.py                                   -> menu interaktif
    python pdf_tools.py merge a.pdf b.pdf -o hasil.pdf
    python pdf_tools.py split laporan.pdf -o folder_hasil
    python pdf_tools.py watermark laporan.pdf -t "RAHASIA" -o hasil.pdf
    python pdf_tools.py lock laporan.pdf -p rahasia123 -o terkunci.pdf
    python pdf_tools.py unlock terkunci.pdf -o terbuka.pdf
    python pdf_tools.py <perintah> --help                 -> bantuan tiap perintah
"""

import argparse
import getpass
import math
import os
import sys

from pypdf import PdfReader, PdfWriter
from pypdf.errors import DependencyError, PdfReadError
from pypdf.generic import (
    DecodedStreamObject,
    DictionaryObject,
    FloatObject,
    NameObject,
)


# ===========================================================================
# BAGIAN 1. FUNGSI BANTU (dipakai oleh semua fitur)
# ===========================================================================

def parse_page_range(range_text, total_pages):
    """
    Mengubah teks rentang halaman seperti "1-3,5,8-" menjadi list indeks
    halaman berbasis 0 (pypdf menghitung halaman mulai dari 0).

    Contoh (total_pages = 10):
        "1-3"   -> [0, 1, 2]
        "5"     -> [4]
        "1-3,5" -> [0, 1, 2, 4]
        "8-"    -> [7, 8, 9]   (dari halaman 8 sampai akhir)
    """
    pages = []
    for part in range_text.split(","):
        part = part.strip()
        if not part:
            continue

        try:
            if "-" in part:
                start_text, end_text = part.split("-", 1)
                start = int(start_text) if start_text.strip() else 1
                end = int(end_text) if end_text.strip() else total_pages
            else:
                start = end = int(part)
        except ValueError:
            raise ValueError(f"Rentang '{part}' bukan angka yang valid.")

        if start < 1 or end > total_pages or start > end:
            raise ValueError(
                f"Rentang '{part}' tidak valid (PDF ini hanya punya {total_pages} halaman)."
            )
        pages.extend(range(start - 1, end))

    if not pages:
        raise ValueError("Rentang halaman kosong.")
    return pages


def split_path_and_range(item):
    """
    Memisahkan input "file.pdf:1-3" menjadi ("file.pdf", "1-3").
    Kalau tidak ada rentang, hasilnya ("file.pdf", None).
    Pakai rsplit agar path Windows seperti "C:\\data\\a.pdf" tidak ikut terpotong.
    """
    if ":" in item:
        path, maybe_range = item.rsplit(":", 1)
        if maybe_range and all(ch.isdigit() or ch in "-, " for ch in maybe_range):
            return path, maybe_range
    return item, None


def ensure_pdf_extension(path):
    """Menambahkan .pdf di akhir nama file jika belum ada."""
    return path if path.lower().endswith(".pdf") else path + ".pdf"


def check_output(output_path, input_paths, overwrite):
    """Memastikan file output aman ditulis."""
    if os.path.exists(output_path) and not overwrite:
        raise FileExistsError(
            f"File '{output_path}' sudah ada. Pakai opsi --overwrite untuk menimpanya."
        )
    for p in input_paths:
        if os.path.abspath(p) == os.path.abspath(output_path):
            raise ValueError("File output tidak boleh sama dengan file input.")


def open_reader(path, password=None):
    """
    Membuka PDF dengan PdfReader. Kalau PDF dikunci password dan password
    belum diberikan, pengguna diminta mengetiknya.
    """
    if not os.path.isfile(path):
        raise FileNotFoundError(
            f"File tidak ditemukan: {path}\n       (dicari di: {os.path.abspath(path)})"
        )

    reader = PdfReader(path)
    if reader.is_encrypted:
        if password is None:
            password = getpass.getpass(
                f"  '{os.path.basename(path)}' terkunci. Masukkan password: "
            )
        if not reader.decrypt(password):
            raise PermissionError(f"Password salah untuk file: {path}")
    return reader


def save_writer(writer, output_path):
    """Menyimpan PdfWriter ke disk. 'wb' = write binary, karena PDF file biner."""
    folder = os.path.dirname(output_path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(output_path, "wb") as f:
        writer.write(f)


def collect_pdfs_from_folder(folder):
    """Mengambil semua file .pdf dalam folder, diurutkan berdasarkan nama."""
    if not os.path.isdir(folder):
        raise FileNotFoundError(f"Folder tidak ditemukan: {folder}")
    files = [
        os.path.join(folder, name)
        for name in sorted(os.listdir(folder), key=str.lower)
        if name.lower().endswith(".pdf")
    ]
    if not files:
        raise FileNotFoundError(f"Tidak ada file PDF di folder: {folder}")
    return files


# ===========================================================================
# BAGIAN 2. FITUR MERGE (menggabungkan PDF)
# ===========================================================================

def merge_pdfs(items, output_path, overwrite=False):
    """
    Menggabungkan PDF sesuai urutan di `items`.
    items : list string "path.pdf" atau "path.pdf:rentang"
    Mengembalikan (nama_file_output, jumlah_halaman).
    """
    if not items:
        raise ValueError("Minimal butuh 1 file PDF.")

    output_path = ensure_pdf_extension(output_path)
    check_output(output_path, [split_path_and_range(i)[0] for i in items], overwrite)

    writer = PdfWriter()  # "dokumen kosong" tempat semua halaman dikumpulkan

    for number, item in enumerate(items, start=1):
        path, range_text = split_path_and_range(item)
        reader = open_reader(path)
        total = len(reader.pages)

        if range_text:
            pages = parse_page_range(range_text, total)
            writer.append(reader, pages=pages)
            info = f"halaman {range_text} ({len(pages)} hlm)"
        else:
            writer.append(reader)
            info = f"semua halaman ({total} hlm)"

        print(f"  [{number}] {os.path.basename(path)} -> {info}")

    save_writer(writer, output_path)
    return output_path, len(writer.pages)


# ===========================================================================
# BAGIAN 3. FITUR SPLIT (memecah PDF)
# ===========================================================================

def split_pdf(input_path, output_dir=None, ranges=None, every=None, overwrite=False):
    """
    Memecah satu PDF menjadi beberapa file. Ada 3 mode:

    1. Default (ranges & every kosong): tiap halaman jadi 1 file.
    2. every=N : tiap N halaman jadi 1 file (mis. 10 halaman, N=3 -> 4 file).
    3. ranges=["1-3", "4-6,9"] : tiap rentang jadi 1 file.

    Hasil disimpan di output_dir dengan nama: <namaasli>_bagian<nomor>.pdf
    Mengembalikan list nama file yang dibuat.
    """
    reader = open_reader(input_path)
    total = len(reader.pages)
    base_name = os.path.splitext(os.path.basename(input_path))[0]

    if output_dir is None:
        output_dir = base_name + "_split"

    # Tentukan kelompok halaman untuk setiap file hasil
    if ranges:
        groups = [(r, parse_page_range(r, total)) for r in ranges]
    elif every:
        if every < 1:
            raise ValueError("Nilai --every minimal 1.")
        groups = []
        for start in range(0, total, every):
            end = min(start + every, total)
            groups.append((f"{start + 1}-{end}", list(range(start, end))))
    else:
        groups = [(str(i + 1), [i]) for i in range(total)]

    # Jumlah digit untuk penomoran, agar urut rapi: 01, 02, ... 10
    digits = len(str(len(groups)))
    created = []

    for number, (label, pages) in enumerate(groups, start=1):
        output_path = os.path.join(output_dir, f"{base_name}_bagian{number:0{digits}d}.pdf")
        check_output(output_path, [input_path], overwrite)

        writer = PdfWriter()
        for page_index in pages:
            writer.add_page(reader.pages[page_index])
        save_writer(writer, output_path)

        print(f"  [{number}] halaman {label} -> {output_path}")
        created.append(output_path)

    return created


# ===========================================================================
# BAGIAN 4. FITUR WATERMARK
# ===========================================================================

def _text_width_estimate(text, font_size):
    """
    Perkiraan lebar teks (dalam satuan poin PDF) untuk font Helvetica-Bold.
    Tidak 100% presisi, tapi cukup untuk menaruh teks kira-kira di tengah.
    """
    width = 0.0
    for ch in text:
        if ch == " ":
            width += 0.28
        elif ch.isupper():
            width += 0.72
        elif ch.isdigit():
            width += 0.56
        else:
            width += 0.58
    return width * font_size


def make_text_stamp(text, page_width, page_height, font_size=None,
                    opacity=0.3, angle=45, gray=0.5):
    """
    Membuat 1 halaman PDF transparan berisi teks miring di tengah.
    Halaman ini nanti "ditumpuk" di atas setiap halaman dokumen.

    Dibuat langsung dengan perintah gambar PDF (content stream), jadi
    tidak perlu library tambahan seperti reportlab.
    """
    # Ukuran font otomatis: panjang teks kira-kira 60% dari diagonal halaman
    if font_size is None:
        diagonal = math.hypot(page_width, page_height)
        unit_width = _text_width_estimate(text, 1) or 1
        font_size = min(150, max(10, diagonal * 0.6 / unit_width))

    # Hitung posisi awal teks agar titik tengah teks = titik tengah halaman
    rad = math.radians(angle)
    cos_a, sin_a = math.cos(rad), math.sin(rad)
    offset_x = -_text_width_estimate(text, font_size) / 2
    offset_y = -font_size * 0.35
    start_x = page_width / 2 + offset_x * cos_a - offset_y * sin_a
    start_y = page_height / 2 + offset_x * sin_a + offset_y * cos_a

    # Teks di PDF ditulis di dalam tanda ( ). Karakter \ ( ) harus di-escape.
    raw = text.encode("cp1252", errors="replace")
    safe = raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")

    # Perintah gambar PDF:
    #  q / Q      = simpan / kembalikan state grafis
    #  /GS1 gs    = pakai pengaturan transparansi
    #  g          = warna abu-abu (0 hitam, 1 putih)
    #  BT / ET    = mulai / selesai menulis teks
    #  Tf         = pilih font dan ukuran
    #  Tm         = matriks posisi + rotasi teks
    #  Tj         = tulis teks
    content = (
        f"q /GS1 gs {gray:.2f} g BT /F1 {font_size:.2f} Tf "
        f"{cos_a:.4f} {sin_a:.4f} {-sin_a:.4f} {cos_a:.4f} {start_x:.2f} {start_y:.2f} Tm ("
    ).encode("latin-1") + safe + b") Tj ET Q"

    writer = PdfWriter()
    page = writer.add_blank_page(width=page_width, height=page_height)

    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica-Bold"),
        NameObject("/Encoding"): NameObject("/WinAnsiEncoding"),
    })
    transparency = DictionaryObject({
        NameObject("/Type"): NameObject("/ExtGState"),
        NameObject("/ca"): FloatObject(opacity),  # transparansi isi
        NameObject("/CA"): FloatObject(opacity),  # transparansi garis
    })
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
        NameObject("/ExtGState"): DictionaryObject({NameObject("/GS1"): transparency}),
    })

    stream = DecodedStreamObject()
    stream.set_data(content)
    page.replace_contents(stream)
    return page


def add_watermark(input_path, output_path, text=None, stamp_pdf=None,
                  font_size=None, opacity=0.3, angle=45, pages_text=None,
                  under=False, overwrite=False):
    """
    Menambahkan watermark ke PDF.

    text      : teks watermark, mis. "RAHASIA"
    stamp_pdf : ATAU file PDF berisi logo/desain watermark (halaman pertamanya dipakai)
    pages_text: rentang halaman yang diberi watermark (default: semua)
    under     : True = watermark di belakang isi halaman
    """
    if not text and not stamp_pdf:
        raise ValueError("Isi teks watermark (-t) atau file watermark PDF (-w).")
    if not 0 < opacity <= 1:
        raise ValueError("Opacity harus antara 0 dan 1, mis. 0.3")

    output_path = ensure_pdf_extension(output_path)
    check_output(output_path, [input_path], overwrite)

    reader = open_reader(input_path)
    writer = PdfWriter(clone_from=reader)  # salin seluruh isi PDF asli

    total = len(writer.pages)
    targets = parse_page_range(pages_text, total) if pages_text else range(total)

    stamp_page = None
    if stamp_pdf:
        stamp_page = open_reader(stamp_pdf).pages[0]

    cache = {}  # stempel teks disimpan per ukuran halaman agar tidak dibuat ulang
    for index in targets:
        page = writer.pages[index]
        if stamp_page is None:
            w = float(page.mediabox.width)
            h = float(page.mediabox.height)
            key = (round(w), round(h))
            if key not in cache:
                cache[key] = make_text_stamp(text, w, h, font_size, opacity, angle)
            stamp = cache[key]
        else:
            stamp = stamp_page

        # merge_page = tumpuk halaman stempel ke halaman dokumen
        page.merge_page(stamp, over=not under)

    save_writer(writer, output_path)
    return output_path, len(list(targets))


# ===========================================================================
# BAGIAN 5. FITUR LOCK & UNLOCK (kunci / buka password)
# ===========================================================================

def lock_pdf(input_path, output_path, user_password, owner_password=None,
             allow_print=True, overwrite=False):
    """
    Mengunci PDF dengan password.

    user_password  : password untuk MEMBUKA file
    owner_password : password pemilik (untuk mengubah izin). Default = user_password
    allow_print    : False = file tidak boleh dicetak (dihormati oleh PDF reader)
    """
    if not user_password:
        raise ValueError("Password tidak boleh kosong.")

    output_path = ensure_pdf_extension(output_path)
    check_output(output_path, [input_path], overwrite)

    reader = open_reader(input_path)
    writer = PdfWriter(clone_from=reader)

    # Izin (permissions) mengikuti standar PDF. 4 = boleh cetak.
    # -1 artinya semua izin aktif.
    permissions = -1 if allow_print else -1 & ~4

    try:
        # AES-256 = enkripsi modern & kuat. Butuh library 'cryptography'.
        writer.encrypt(
            user_password=user_password,
            owner_password=owner_password or user_password,
            algorithm="AES-256",
            permissions_flag=permissions,
        )
        algorithm = "AES-256"
    except DependencyError:
        # Jika 'cryptography' belum diinstal, pakai RC4-128 (lebih lemah)
        print("  ! Library 'cryptography' belum terpasang, memakai RC4-128 (lebih lemah).")
        print("    Saran: pip install cryptography")
        writer.encrypt(
            user_password=user_password,
            owner_password=owner_password or user_password,
            algorithm="RC4-128",
            permissions_flag=permissions,
        )
        algorithm = "RC4-128"

    save_writer(writer, output_path)
    return output_path, algorithm


def unlock_pdf(input_path, output_path, password=None, overwrite=False):
    """Membuka kunci PDF (password wajib benar), lalu menyimpan versi tanpa password."""
    output_path = ensure_pdf_extension(output_path)
    check_output(output_path, [input_path], overwrite)

    reader = open_reader(input_path, password)
    if not reader.is_encrypted:
        print("  (File ini memang tidak dikunci, tetap disalin.)")

    writer = PdfWriter()
    writer.append(reader)
    save_writer(writer, output_path)
    return output_path


# ===========================================================================
# BAGIAN 6. MENU INTERAKTIF (jika program dijalankan tanpa argumen)
# ===========================================================================

def clean_path(text):
    """
    Merapikan path yang diketik / di-drag ke terminal:
      - "C:\\a b\\x.pdf"   (Copy as path)        -> C:\\a b\\x.pdf
      - & 'C:\\a b\\x.pdf' (drag di PowerShell)  -> C:\\a b\\x.pdf
      - ~\\Downloads\\x.pdf                      -> C:\\Users\\<nama>\\Downloads\\x.pdf
    """
    text = text.strip()
    if text.startswith("& "):          # PowerShell menambahkan "& " saat drag & drop
        text = text[2:].strip()
    text = text.strip('"').strip("'").strip()
    return os.path.expandvars(os.path.expanduser(text))


def explain_missing(path):
    """Menampilkan petunjuk kenapa file tidak ditemukan."""
    full = os.path.abspath(path)
    print(f"  ! File tidak ditemukan.")
    print(f"    Path yang dicari : {full}")

    if os.path.isfile(full + ".pdf"):
        print(f"    Mungkin maksudnya: {path}.pdf")
        return

    folder = os.path.dirname(full)
    if not os.path.isdir(folder):
        print(f"    Folder '{folder}' juga tidak ada. Periksa ejaan path-nya.")
        return

    pdfs = sorted(n for n in os.listdir(folder) if n.lower().endswith(".pdf"))
    if pdfs:
        print(f"    PDF yang ada di folder itu:")
        for name in pdfs[:10]:
            print(f"      - {name}")
        if len(pdfs) > 10:
            print(f"      ... dan {len(pdfs) - 10} file lain")
    else:
        print("    Tidak ada file PDF sama sekali di folder itu.")


def ask(prompt, default=None, is_path=True):
    """input() yang merapikan path/teks dan memakai nilai default jika kosong."""
    suffix = f" (default: {default})" if default else ""
    raw = input(f"{prompt}{suffix}: ")
    value = clean_path(raw) if is_path else raw.strip()
    return value or default


def ask_existing_file(prompt):
    """Terus bertanya sampai file yang dimasukkan benar-benar ada."""
    while True:
        path = ask(prompt)
        if path and os.path.isfile(path):
            return path
        if path:
            explain_missing(path)
        print("    Coba lagi.\n")


def ask_overwrite(path):
    """Kalau file output sudah ada, tanya apakah boleh ditimpa."""
    if os.path.exists(path):
        return input(f"  '{path}' sudah ada. Timpa? (y/n): ").strip().lower() == "y"
    return False


def menu_merge():
    print("\nMasukkan file PDF satu per satu (boleh pakai rentang, mis. a.pdf:1-3).")
    print("Tekan ENTER kosong jika sudah selesai.")
    items = []
    while True:
        item = ask(f"File ke-{len(items) + 1}")
        if not item:
            break
        path = split_path_and_range(item)[0]
        if not os.path.isfile(path):
            explain_missing(path)
            print("    Coba lagi.\n")
            continue
        items.append(item)
    if not items:
        print("Tidak ada file. Kembali ke menu.")
        return
    output = ensure_pdf_extension(ask("Nama file hasil", "merged.pdf"))
    result, pages = merge_pdfs(items, output, ask_overwrite(output))
    print(f"\nBerhasil! {result} ({pages} halaman)")


def menu_split():
    path = ask_existing_file("File PDF yang mau dipecah")
    print("Mode split:")
    print("  1. Tiap halaman jadi 1 file")
    print("  2. Tiap N halaman jadi 1 file")
    print("  3. Berdasarkan rentang (mis. 1-3 ; 4-6)")
    mode = ask("Pilih mode", "1")

    ranges, every = None, None
    if mode == "2":
        every = int(ask("Berapa halaman per file", "2"))
    elif mode == "3":
        text = ask("Rentang, pisahkan dengan ';' (contoh: 1-3;4-6,9)")
        ranges = [r.strip() for r in text.split(";") if r.strip()]

    base = os.path.splitext(os.path.basename(path))[0]
    folder = ask("Folder hasil", base + "_split")
    files = split_pdf(path, folder, ranges, every, overwrite=True)
    print(f"\nBerhasil! {len(files)} file dibuat di folder '{folder}'.")


def menu_watermark():
    path = ask_existing_file("File PDF yang mau diberi watermark")
    jenis = ask("Jenis watermark: 1. Teks  2. Dari file PDF", "1")

    text, stamp = None, None
    if jenis == "2":
        stamp = ask_existing_file("File PDF watermark (logo/desain)")
    else:
        text = ask("Teks watermark", "RAHASIA", is_path=False)

    opacity = float(ask("Transparansi 0.1-1.0", "0.3"))
    output = ensure_pdf_extension(ask("Nama file hasil", "watermarked.pdf"))
    result, count = add_watermark(path, output, text=text, stamp_pdf=stamp,
                                  opacity=opacity, overwrite=ask_overwrite(output))
    print(f"\nBerhasil! {count} halaman diberi watermark -> {result}")


def menu_lock():
    path = ask_existing_file("File PDF yang mau dikunci")
    while True:
        pw = getpass.getpass("Password baru: ")
        if pw and pw == getpass.getpass("Ulangi password: "):
            break
        print("  ! Password kosong atau tidak sama, coba lagi.")
    no_print = ask("Larang file dicetak? (y/n)", "n").lower() == "y"
    output = ensure_pdf_extension(ask("Nama file hasil", "locked.pdf"))
    result, algo = lock_pdf(path, output, pw, allow_print=not no_print,
                            overwrite=ask_overwrite(output))
    print(f"\nBerhasil! File dikunci ({algo}) -> {result}")


def menu_unlock():
    path = ask_existing_file("File PDF yang mau dibuka kuncinya")
    output = ensure_pdf_extension(ask("Nama file hasil", "unlocked.pdf"))
    result = unlock_pdf(path, output, overwrite=ask_overwrite(output))
    print(f"\nBerhasil! Kunci dibuka -> {result}")


def interactive_menu():
    actions = {
        "1": ("Gabungkan PDF (merge)", menu_merge),
        "2": ("Pecah PDF (split)", menu_split),
        "3": ("Tambah watermark", menu_watermark),
        "4": ("Kunci PDF dengan password", menu_lock),
        "5": ("Buka kunci PDF", menu_unlock),
    }
    while True:
        print("\n" + "=" * 45)
        print("              PDF TOOLS")
        print("=" * 45)
        for key, (label, _) in actions.items():
            print(f"  {key}. {label}")
        print("  0. Keluar")
        choice = input("Pilih menu: ").strip()

        if choice == "0":
            print("Sampai jumpa!")
            return
        if choice not in actions:
            print("  ! Pilihan tidak ada.")
            continue

        # Error di satu fitur tidak membuat program keluar, cukup kembali ke menu
        try:
            actions[choice][1]()
        except (FileNotFoundError, FileExistsError, PermissionError,
                ValueError, PdfReadError, DependencyError) as e:
            print(f"\nError: {e}")


# ===========================================================================
# BAGIAN 7. MODE PERINTAH (argparse dengan sub-perintah)
# ===========================================================================

def build_parser():
    parser = argparse.ArgumentParser(
        description="Alat PDF di terminal: merge, split, watermark, lock, unlock.",
        epilog="Jalankan tanpa argumen untuk menu interaktif. "
               "Bantuan tiap perintah: python pdf_tools.py <perintah> --help",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="perintah")

    # --- merge ---
    p = sub.add_parser("merge", help="Gabungkan beberapa PDF")
    p.add_argument("files", nargs="*", help="File PDF (urut). Bisa 'a.pdf:1-3'")
    p.add_argument("-d", "--dir", help="Gabungkan semua PDF dalam folder ini")
    p.add_argument("-o", "--output", default="merged.pdf", help="File hasil (default: merged.pdf)")
    p.add_argument("--overwrite", action="store_true", help="Timpa file hasil jika sudah ada")

    # --- split ---
    p = sub.add_parser("split", help="Pecah PDF menjadi beberapa file")
    p.add_argument("file", help="File PDF yang mau dipecah")
    p.add_argument("-o", "--output", help="Folder hasil (default: <nama>_split)")
    group = p.add_mutually_exclusive_group()
    group.add_argument("-n", "--every", type=int, help="Tiap N halaman jadi 1 file")
    group.add_argument("-r", "--range", action="append", dest="ranges",
                       help="Rentang per file, boleh diulang: -r 1-3 -r 4-6,9")
    p.add_argument("--overwrite", action="store_true", help="Timpa file hasil jika sudah ada")

    # --- watermark ---
    p = sub.add_parser("watermark", help="Tambah watermark teks / PDF")
    p.add_argument("file", help="File PDF sumber")
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("-t", "--text", help="Teks watermark, mis. \"RAHASIA\"")
    src.add_argument("-w", "--stamp", help="File PDF berisi logo/desain watermark")
    p.add_argument("-o", "--output", default="watermarked.pdf", help="File hasil")
    p.add_argument("--opacity", type=float, default=0.3, help="Transparansi 0-1 (default 0.3)")
    p.add_argument("--size", type=float, help="Ukuran font (default: otomatis)")
    p.add_argument("--angle", type=float, default=45, help="Sudut kemiringan teks (default 45)")
    p.add_argument("--pages", help="Halaman yang diberi watermark, mis. 1-3,5 (default semua)")
    p.add_argument("--under", action="store_true", help="Taruh watermark di belakang isi")
    p.add_argument("--overwrite", action="store_true", help="Timpa file hasil jika sudah ada")

    # --- lock ---
    p = sub.add_parser("lock", help="Kunci PDF dengan password")
    p.add_argument("file", help="File PDF sumber")
    p.add_argument("-p", "--password", help="Password (jika kosong, akan ditanya tersembunyi)")
    p.add_argument("--owner-password", help="Password pemilik (default sama dengan password)")
    p.add_argument("--no-print", action="store_true", help="Larang file dicetak")
    p.add_argument("-o", "--output", default="locked.pdf", help="File hasil")
    p.add_argument("--overwrite", action="store_true", help="Timpa file hasil jika sudah ada")

    # --- unlock ---
    p = sub.add_parser("unlock", help="Buka kunci PDF (harus tahu password)")
    p.add_argument("file", help="File PDF terkunci")
    p.add_argument("-p", "--password", help="Password (jika kosong, akan ditanya)")
    p.add_argument("-o", "--output", default="unlocked.pdf", help="File hasil")
    p.add_argument("--overwrite", action="store_true", help="Timpa file hasil jika sudah ada")

    return parser


def run_command(args):
    """Menjalankan fungsi sesuai sub-perintah yang dipilih."""
    if args.command == "merge":
        items = list(args.files)
        if args.dir:
            items = collect_pdfs_from_folder(args.dir) + items
        if not items:
            raise ValueError("Belum ada file PDF. Masukkan nama file atau pakai -d <folder>.")
        print(f"Menggabungkan {len(items)} file...")
        result, pages = merge_pdfs(items, args.output, args.overwrite)
        print(f"\nBerhasil! {result} ({pages} halaman)")

    elif args.command == "split":
        print(f"Memecah {args.file}...")
        files = split_pdf(args.file, args.output, args.ranges, args.every, args.overwrite)
        print(f"\nBerhasil! {len(files)} file dibuat.")

    elif args.command == "watermark":
        result, count = add_watermark(
            args.file, args.output, text=args.text, stamp_pdf=args.stamp,
            font_size=args.size, opacity=args.opacity, angle=args.angle,
            pages_text=args.pages, under=args.under, overwrite=args.overwrite,
        )
        print(f"Berhasil! {count} halaman diberi watermark -> {result}")

    elif args.command == "lock":
        password = args.password or getpass.getpass("Password baru: ")
        result, algo = lock_pdf(args.file, args.output, password, args.owner_password,
                                allow_print=not args.no_print, overwrite=args.overwrite)
        print(f"Berhasil! File dikunci ({algo}) -> {result}")

    elif args.command == "unlock":
        result = unlock_pdf(args.file, args.output, args.password, args.overwrite)
        print(f"Berhasil! Kunci dibuka -> {result}")


def main():
    if len(sys.argv) == 1:
        interactive_menu()
    else:
        run_command(build_parser().parse_args())


# ===========================================================================
# BAGIAN 8. TITIK MASUK PROGRAM + PENANGANAN ERROR
# ===========================================================================

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nDibatalkan oleh pengguna.")
        sys.exit(1)
    except (FileNotFoundError, FileExistsError, PermissionError, ValueError) as e:
        print(f"\nError: {e}")
        sys.exit(1)
    except PdfReadError as e:
        print(f"\nError: File PDF rusak atau tidak bisa dibaca ({e})")
        sys.exit(1)
    except DependencyError:
        print(
            "\nError: library cryptography belum terpasang. "
            "Jalankan: python -m pip install 'pypdf[crypto]'"
        )
        sys.exit(1)
