# TK-ACO-1
Tugas Kelompok DDP-I ACO-1
PDFTools
Aplikasi terminal berbasis Python untuk menggabungkan, memecah, memberi watermark, mengunci, dan membuka kunci file PDF. Semua proses berjalan di komputer pengguna dan program bisa dipakai tanpa internet.

Video demo dan penjelasan: https://youtu.be/aEQxRuWEZ40

===========================================

Buatlah folder untuk PDFTools dan pastikan folder tersebut memiliki:
- file pdf_tools.py
- file requirements.txt
- PDF file(s) yang ingin diubah

Atau dapat dilakukan dengan clone repositori ini:
git clone https://github.com/radhiramadhan/TK-ACO-1.git 
cd TK-ACO-1

INSTALASI:

macOS
python3 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt

Windows
py -m venv venv
venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

CARA PAKAI:

python pdf_tools.py

Pilih fitur dengan angka (input angka 1-5) dan ikuti pertanyaan selanjutnya.

===========================================

LATAR BELAKANG

PDF dipakai hampir semua urusan sehari-hari: tugas kuliah, laporan, berkas pendaftaran, dll. Dalam pemakaian sehari-hari kita sering perlu:
- menggabungkan beberapa file karena portal hanya menerima satu berkas,
- mengambil halaman tertentu dari dokumen yang terlalu besar,
- mengunci dokumen dengan password agar data pribadi tidak bocor,
- memberi watermark agar dokumen tidak mudah diklaim atau disalahgunakan.

Ada beberapa website yang dapat membantu mengatasi masalah-masalah tersebut, tetapi dokumen harus diunggah ke server pihak lain (berisiko untuk KTP, ijazah, atau berkas-berkas lain), versi gratisnya umumnya dibatasi ukuran file dan jumlah proses, dan semuanya butuh koneksi internet. PDF Tools menyatukan fitur-fitur itu dalam satu alat yang dapat dijalan sepenuhnya pada komputer/laptop sendiri.

===========================================

FITUR

* Merge: Gabungkan beberapa PDF sesuai urutan, bisa memilih halaman tertentu (file.pdf:1-3) atau menggabungkan semua PDF dalam satu folder

* Split: Pecah PDF per halaman, per n halaman, atau per rentang halaman

* Watermark: Tambah watermark teks (miring transparan) atau dari file PDF lain; bisa di depan atau di belakang isi dan hanya di halaman tertentu

* Lock: Kunci PDF dengan password (AES-256 bila library cryptography terpasang), dengan opsi melarang pencetakan

* Unlock: Buka kunci PDF dan simpan sebagai file baru (password harus diketahui).
