# -*- coding: utf-8 -*-
from __future__ import annotations

import os
import queue
import re
import shutil
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

APP_TITLE = "Baixador de YouTube v3.1"
APP_SUBTITLE = "Playlist ou vídeo único com barra de progresso e modo MP4 mais compatível com Windows 11"
APP_CREATOR = "Magdiel Patricio Torquet"
APP_DIR = Path(__file__).resolve().parent

VIDEO_QUALITIES = {
    "MP4 1080p": "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[height<=1080][ext=mp4]/bv*[height<=1080]+ba/b[height<=1080]/best[height<=1080]/best",
    "MP4 720p": "bv*[height<=720][ext=mp4]+ba[ext=m4a]/b[height<=720][ext=mp4]/bv*[height<=720]+ba/b[height<=720]/best[height<=720]/best",
    "MP4 480p": "bv*[height<=480][ext=mp4]+ba[ext=m4a]/b[height<=480][ext=mp4]/bv*[height<=480]+ba/b[height<=480]/best[height<=480]/best",
    "MP4 360p": "bv*[height<=360][ext=mp4]+ba[ext=m4a]/b[height<=360][ext=mp4]/bv*[height<=360]+ba/b[height<=360]/best[height<=360]/best",
    "Melhor disponivel": "bestvideo*+bestaudio/best",
}

VIDEO_QUALITIES_NO_FFMPEG = {
    "MP4 1080p": "b[height<=1080][ext=mp4]/best[height<=1080]/best",
    "MP4 720p": "b[height<=720][ext=mp4]/best[height<=720]/best",
    "MP4 480p": "b[height<=480][ext=mp4]/best[height<=480]/best",
    "MP4 360p": "b[height<=360][ext=mp4]/best[height<=360]/best",
    "Melhor disponivel": "best",
}


class GuiLogger:
    def __init__(self, q: queue.Queue):
        self.q = q

    def debug(self, msg):
        if msg:
            self.q.put(("log", str(msg)))
            self._parse_item_line(str(msg))

    def warning(self, msg):
        if msg:
            self.q.put(("log", "AVISO: " + str(msg)))

    def error(self, msg):
        if msg:
            self.q.put(("log", "ERRO: " + str(msg)))

    def _parse_item_line(self, text: str):
        match = re.search(r"Downloading item\s+(\d+)\s+of\s+(\d+)", text)
        if match:
            current = int(match.group(1))
            total = int(match.group(2))
            self.q.put(("playlist_position", {"current": current, "total": total}))


def format_bytes(num: float | int | None) -> str:
    if not num:
        return "0 B"
    value = float(num)
    units = ["B", "KB", "MB", "GB", "TB"]
    for unit in units:
        if value < 1024 or unit == units[-1]:
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


def format_speed(num: float | int | None) -> str:
    if not num:
        return "--"
    return f"{format_bytes(num)}/s"


def format_eta(seconds: float | int | None) -> str:
    if seconds is None:
        return "--"
    seconds = int(max(0, seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def find_ffmpeg() -> str:
    candidates = [
        APP_DIR / "ffmpeg" / "bin" / "ffmpeg.exe",
        APP_DIR / "ffmpeg.exe",
        APP_DIR / "bin" / "ffmpeg.exe",
    ]
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    in_path = shutil.which("ffmpeg")
    return in_path or ""


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("1120x820")
        self.root.minsize(980, 700)

        self.queue: queue.Queue = queue.Queue()
        self.worker: threading.Thread | None = None
        self.cancel_requested = False

        self.url_var = tk.StringVar()
        self.output_var = tk.StringVar(value=str(Path.home() / "Downloads" / "YouTube"))
        self.mode_var = tk.StringVar(value="Vídeo MP4 compatível")
        self.source_var = tk.StringVar(value="Video unico")
        self.quality_var = tk.StringVar(value="MP4 720p")
        self.name_folder_var = tk.BooleanVar(value=True)
        self.use_archive_var = tk.BooleanVar(value=True)
        self.limit_var = tk.StringVar(value="")
        self.cookies_var = tk.StringVar(value="")
        self.status_var = tk.StringVar(value="Pronto.")
        self.info_title_var = tk.StringVar(value="Título: ainda não analisado")
        self.info_count_var = tk.StringVar(value="Itens: --")
        self.info_ffmpeg_var = tk.StringVar(value="FFmpeg: verificando...")
        self.current_item_var = tk.StringVar(value="Item atual: --")
        self.current_stats_var = tk.StringVar(value="Progresso do item: 0% | Velocidade: -- | ETA: --")
        self.overall_stats_var = tk.StringVar(value="Progresso total: 0 de 0")
        self.current_progress = tk.DoubleVar(value=0.0)
        self.overall_progress = tk.DoubleVar(value=0.0)

        self.total_items = 0
        self.completed_items = 0
        self.failed_items = 0
        self.last_seen_playlist_index = 0
        self.ffmpeg_path = find_ffmpeg()

        self._build_ui()
        self._refresh_ffmpeg_label()
        self.root.after(120, self._poll_queue)

    def _build_ui(self):
        outer = ttk.Frame(self.root, padding=12)
        outer.pack(fill="both", expand=True)

        ttk.Label(outer, text=APP_TITLE, font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(outer, text=APP_SUBTITLE).pack(anchor="w", pady=(0, 10))

        top_card = ttk.LabelFrame(outer, text="Configurações", padding=12)
        top_card.pack(fill="x")

        ttk.Label(top_card, text="Link do YouTube:").grid(row=0, column=0, sticky="w", pady=4)
        ttk.Entry(top_card, textvariable=self.url_var, width=92).grid(row=0, column=1, columnspan=4, sticky="ew", pady=4)
        ttk.Button(top_card, text="Analisar link", command=self.analyze_link).grid(row=0, column=5, padx=(8, 0), pady=4, sticky="ew")

        ttk.Label(top_card, text="Pasta de saída:").grid(row=1, column=0, sticky="w", pady=4)
        ttk.Entry(top_card, textvariable=self.output_var, width=72).grid(row=1, column=1, columnspan=3, sticky="ew", pady=4)
        ttk.Button(top_card, text="Escolher pasta", command=self.choose_output).grid(row=1, column=4, padx=(8, 0), pady=4, sticky="ew")
        ttk.Button(top_card, text="Abrir pasta", command=self.open_output_folder).grid(row=1, column=5, padx=(8, 0), pady=4, sticky="ew")

        ttk.Label(top_card, text="Modo:").grid(row=2, column=0, sticky="w", pady=4)
        ttk.Combobox(
            top_card,
            textvariable=self.mode_var,
            values=[
                "Vídeo MP4 compatível",
                "Apenas áudio MP3",
                "Melhor qualidade disponível",
            ],
            state="readonly",
            width=34,
        ).grid(row=2, column=1, sticky="w", pady=4)

        ttk.Label(top_card, text="Baixar:").grid(row=2, column=2, sticky="e", pady=4)
        ttk.Combobox(
            top_card,
            textvariable=self.source_var,
            values=["Video unico", "Playlist"],
            state="readonly",
            width=16,
        ).grid(row=2, column=3, sticky="w", pady=4)

        ttk.Label(top_card, text="Qualidade:").grid(row=2, column=4, sticky="e", pady=4)
        ttk.Combobox(
            top_card,
            textvariable=self.quality_var,
            values=list(VIDEO_QUALITIES.keys()),
            state="readonly",
            width=18,
        ).grid(row=2, column=5, sticky="w", pady=4)

        ttk.Label(top_card, text="Limitar itens da playlist (opcional):").grid(row=3, column=0, sticky="w", pady=4)
        ttk.Entry(top_card, textvariable=self.limit_var, width=10).grid(row=3, column=1, sticky="w", pady=4)
        ttk.Label(top_card, text="Use apenas no modo Playlist.").grid(row=3, column=2, columnspan=4, sticky="w", pady=4)

        ttk.Label(top_card, text="cookies.txt (opcional):").grid(row=4, column=0, sticky="w", pady=4)
        ttk.Entry(top_card, textvariable=self.cookies_var, width=72).grid(row=4, column=1, columnspan=3, sticky="ew", pady=4)
        ttk.Button(top_card, text="Escolher cookies", command=self.choose_cookies).grid(row=4, column=4, padx=(8, 0), pady=4, sticky="ew")
        ttk.Button(top_card, text="Limpar cookies", command=lambda: self.cookies_var.set("")).grid(row=4, column=5, padx=(8, 0), pady=4, sticky="ew")

        opts = ttk.Frame(top_card)
        opts.grid(row=5, column=0, columnspan=6, sticky="w", pady=(8, 0))
        ttk.Checkbutton(opts, text="Criar subpasta com nome da playlist", variable=self.name_folder_var).pack(side="left", padx=(0, 18))
        ttk.Checkbutton(opts, text="Evitar repetir itens já baixados", variable=self.use_archive_var).pack(side="left")

        info_card = ttk.LabelFrame(outer, text="Informações do link", padding=12)
        info_card.pack(fill="x", pady=(12, 0))
        ttk.Label(info_card, textvariable=self.info_title_var).pack(anchor="w")
        ttk.Label(info_card, textvariable=self.info_count_var).pack(anchor="w", pady=(4, 0))
        ttk.Label(info_card, textvariable=self.info_ffmpeg_var).pack(anchor="w", pady=(4, 0))

        actions = ttk.Frame(outer)
        actions.pack(fill="x", pady=12)
        self.start_btn = ttk.Button(actions, text="Baixar agora", command=self.start_download)
        self.start_btn.pack(side="left")
        self.stop_btn = ttk.Button(actions, text="Parar", command=self.stop_download, state="disabled")
        self.stop_btn.pack(side="left", padx=(8, 0))
        ttk.Button(actions, text="Atualizar FFmpeg", command=self.refresh_ffmpeg).pack(side="left", padx=(8, 0))
        ttk.Button(actions, text="Limpar log", command=self.clear_log).pack(side="left", padx=(8, 0))

        prog_card = ttk.LabelFrame(outer, text="Progresso", padding=12)
        prog_card.pack(fill="x")
        ttk.Label(prog_card, textvariable=self.current_item_var, font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.current_bar = ttk.Progressbar(prog_card, orient="horizontal", mode="determinate", maximum=100, variable=self.current_progress)
        self.current_bar.pack(fill="x", pady=(6, 2))
        ttk.Label(prog_card, textvariable=self.current_stats_var).pack(anchor="w", pady=(0, 10))

        ttk.Label(prog_card, text="Progresso total da lista", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.overall_bar = ttk.Progressbar(prog_card, orient="horizontal", mode="determinate", maximum=100, variable=self.overall_progress)
        self.overall_bar.pack(fill="x", pady=(6, 2))
        ttk.Label(prog_card, textvariable=self.overall_stats_var).pack(anchor="w")

        status_card = ttk.LabelFrame(outer, text="Status", padding=10)
        status_card.pack(fill="x", pady=(12, 0))
        ttk.Label(status_card, textvariable=self.status_var).pack(anchor="w")

        log_box = ttk.LabelFrame(outer, text="Log", padding=10)
        log_box.pack(fill="both", expand=True, pady=(12, 0))
        self.log = tk.Text(log_box, wrap="word", height=20)
        self.log.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(log_box, orient="vertical", command=self.log.yview)
        scroll.pack(side="right", fill="y")
        self.log.configure(yscrollcommand=scroll.set)

        ttk.Label(outer, text=f"Criado por {APP_CREATOR}").pack(anchor="e", pady=(8, 0))

        for col in range(6):
            top_card.columnconfigure(col, weight=1 if col in (1, 2, 3) else 0)

    def _refresh_ffmpeg_label(self):
        if self.ffmpeg_path:
            self.info_ffmpeg_var.set(f"FFmpeg: encontrado em {self.ffmpeg_path}")
        else:
            self.info_ffmpeg_var.set(
                "FFmpeg: não encontrado. O modo MP4 ainda tenta baixar arquivos prontos, "
                "mas mais vídeos funcionarão depois de rodar 'baixar_ffmpeg_local.bat'."
            )

    def refresh_ffmpeg(self):
        self.ffmpeg_path = find_ffmpeg()
        self._refresh_ffmpeg_label()
        messagebox.showinfo(APP_TITLE, self.info_ffmpeg_var.get())

    def log_line(self, text: str):
        self.log.insert("end", text.rstrip() + "\n")
        self.log.see("end")

    def choose_output(self):
        folder = filedialog.askdirectory(title="Escolher pasta de saída")
        if folder:
            self.output_var.set(folder)

    def open_output_folder(self):
        path = Path(self.output_var.get().strip())
        path.mkdir(parents=True, exist_ok=True)
        os.startfile(str(path))

    def choose_cookies(self):
        path = filedialog.askopenfilename(
            title="Escolher cookies.txt",
            filetypes=[("Arquivo cookies", "*.txt"), ("Todos os arquivos", "*.*")],
        )
        if path:
            self.cookies_var.set(path)

    def clear_log(self):
        self.log.delete("1.0", "end")

    def validate(self, *, require_ffmpeg_for_mp3: bool = True) -> bool:
        url = self.url_var.get().strip()
        out = self.output_var.get().strip()
        if not url:
            messagebox.showerror(APP_TITLE, "Cole o link do vídeo ou da playlist.")
            return False
        if "youtube.com" not in url and "youtu.be" not in url:
            messagebox.showerror(APP_TITLE, "Informe um link do YouTube.")
            return False
        if not out:
            messagebox.showerror(APP_TITLE, "Escolha a pasta de saída.")
            return False

        limit = self.limit_var.get().strip()
        if limit:
            try:
                if int(limit) <= 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror(APP_TITLE, "O limite deve ser um número inteiro positivo.")
                return False

        cookies = self.cookies_var.get().strip()
        if cookies and not Path(cookies).exists():
            messagebox.showerror(APP_TITLE, "O arquivo cookies.txt não foi encontrado.")
            return False

        if require_ffmpeg_for_mp3 and self.mode_var.get() == "Apenas áudio MP3" and not self.ffmpeg_path:
            messagebox.showerror(
                APP_TITLE,
                "Para converter para MP3, o FFmpeg é necessário. Rode o arquivo 'baixar_ffmpeg_local.bat' e depois clique em 'Atualizar FFmpeg'.",
            )
            return False
        return True

    def analyze_link(self):
        if self.worker and self.worker.is_alive():
            messagebox.showwarning(APP_TITLE, "Espere o processo atual terminar primeiro.")
            return
        if not self.validate(require_ffmpeg_for_mp3=False):
            return
        self.status_var.set("Analisando link...")
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="disabled")
        self.log_line("")
        self.log_line("Analisando link...")
        self.worker = threading.Thread(target=self._run_analyze, daemon=True)
        self.worker.start()

    def _run_analyze(self):
        try:
            from yt_dlp import YoutubeDL

            opts = {
                "quiet": True,
                "skip_download": True,
                "extract_flat": True,
                "ignoreerrors": True,
                "noplaylist": self.source_var.get() == "Video unico",
                "logger": GuiLogger(self.queue),
                "cookiefile": self.cookies_var.get().strip() or None,
                "playlist_items": f"1:{self.limit_var.get().strip()}" if self.source_var.get() == "Playlist" and self.limit_var.get().strip() else None,
            }
            with YoutubeDL(opts) as ydl:
                info = ydl.extract_info(self.url_var.get().strip(), download=False)

            if not info:
                self.queue.put(("error", "Não foi possível analisar o link."))
                return

            entries = info.get("entries") or []
            title = info.get("title") or info.get("webpage_url") or "Sem título"
            count = len([e for e in entries if e]) if entries else 1
            self.queue.put(("analysis_done", {"title": title, "count": count}))
        except Exception as e:
            self.queue.put(("error", f"Falha ao analisar o link: {e}"))

    def _build_ydl_opts(self):
        output_dir = Path(self.output_var.get().strip())
        output_dir.mkdir(parents=True, exist_ok=True)
        mode = self.mode_var.get()
        source = self.source_var.get()
        quality = self.quality_var.get()
        limit = self.limit_var.get().strip()
        cookies = self.cookies_var.get().strip()

        if source == "Playlist" and self.name_folder_var.get():
            template = str(output_dir / "%(playlist_title)s" / "%(playlist_index)03d - %(title)s.%(ext)s")
        elif source == "Playlist":
            template = str(output_dir / "%(playlist_index)03d - %(title)s.%(ext)s")
        else:
            template = str(output_dir / "%(title)s.%(ext)s")

        opts: dict = {
            "outtmpl": template,
            "windowsfilenames": True,
            "ignoreerrors": True,
            "continuedl": True,
            "retries": 10,
            "fragment_retries": 10,
            "concurrent_fragment_downloads": 4,
            "noplaylist": source == "Video unico",
            "logger": GuiLogger(self.queue),
            "progress_hooks": [self._progress_hook],
            "cookiefile": cookies or None,
            "playlist_items": f"1:{limit}" if source == "Playlist" and limit else None,
            "overwrites": False,
            "no_warnings": False,
        }

        if self.use_archive_var.get():
            opts["download_archive"] = str(output_dir / "baixados_archive.txt")
        if self.ffmpeg_path:
            opts["ffmpeg_location"] = self.ffmpeg_path

        if mode == "Vídeo MP4 compatível":
            if self.ffmpeg_path:
                opts["format"] = VIDEO_QUALITIES.get(quality, VIDEO_QUALITIES["MP4 720p"])
                opts["merge_output_format"] = "mp4"
            else:
                opts["format"] = VIDEO_QUALITIES_NO_FFMPEG.get(quality, VIDEO_QUALITIES_NO_FFMPEG["MP4 720p"])
        elif mode == "Apenas áudio MP3":
            opts["format"] = "bestaudio/best"
            opts["postprocessors"] = [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "192",
                }
            ]
        else:
            if self.ffmpeg_path:
                opts["format"] = "bestvideo*+bestaudio/best"
                opts["merge_output_format"] = "mp4"
            else:
                opts["format"] = "best"

        return opts

    def start_download(self):
        if self.worker and self.worker.is_alive():
            messagebox.showwarning(APP_TITLE, "Já existe um processo em andamento.")
            return
        if not self.validate():
            return

        self.cancel_requested = False
        self.completed_items = 0
        self.failed_items = 0
        self.last_seen_playlist_index = 0
        self.current_progress.set(0.0)
        self.overall_progress.set(0.0)
        self.current_item_var.set("Item atual: preparando...")
        self.current_stats_var.set("Progresso do item: 0% | Velocidade: -- | ETA: --")

        if self.total_items <= 0:
            limit = self.limit_var.get().strip()
            self.total_items = int(limit) if limit.isdigit() else 0
        self._update_overall_stats()

        self.log_line("")
        self.log_line("Iniciando download...")
        self.log_line(f"Tipo selecionado: {self.source_var.get()}")
        self.log_line(f"Modo selecionado: {self.mode_var.get()}")
        if self.mode_var.get() == "Vídeo MP4 compatível":
            self.log_line(f"Qualidade selecionada: {self.quality_var.get()}")
        if self.ffmpeg_path:
            self.log_line(f"FFmpeg em uso: {self.ffmpeg_path}")
        else:
            self.log_line("FFmpeg não encontrado. O programa vai tentar primeiro formatos MP4 já prontos.")

        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.status_var.set("Baixando...")
        self.worker = threading.Thread(target=self._run_download, daemon=True)
        self.worker.start()

    def _run_download(self):
        try:
            from yt_dlp import YoutubeDL
            from yt_dlp.utils import DownloadCancelled

            opts = self._build_ydl_opts()
            with YoutubeDL(opts) as ydl:
                code = ydl.download([self.url_var.get().strip()])
            if code == 0 and not self.cancel_requested:
                self.queue.put(("done", "Download concluído."))
            elif self.cancel_requested:
                self.queue.put(("cancelled", "Download cancelado pelo usuário."))
            else:
                self.queue.put(("error", f"O processo terminou com código {code}."))
        except Exception as e:
            name = e.__class__.__name__
            if "DownloadCancelled" in name or self.cancel_requested:
                self.queue.put(("cancelled", "Download cancelado pelo usuário."))
            else:
                self.queue.put(("error", f"Erro inesperado: {e}"))

    def _progress_hook(self, data: dict):
        if self.cancel_requested:
            try:
                from yt_dlp.utils import DownloadCancelled
                raise DownloadCancelled("Cancelado pelo usuário.")
            except Exception as exc:
                raise exc

        status = data.get("status")
        info = data.get("info_dict") or {}
        title = info.get("title") or Path(data.get("filename") or data.get("tmpfilename") or "").name or "Sem título"
        playlist_index = info.get("playlist_index")

        if playlist_index:
            try:
                idx = int(playlist_index)
                self.last_seen_playlist_index = max(self.last_seen_playlist_index, idx)
            except Exception:
                pass

        if status == "downloading":
            total = data.get("total_bytes") or data.get("total_bytes_estimate") or 0
            downloaded = data.get("downloaded_bytes") or 0
            pct = (downloaded / total * 100.0) if total else 0.0
            self.queue.put(
                (
                    "progress",
                    {
                        "title": title,
                        "pct": pct,
                        "downloaded": downloaded,
                        "total": total,
                        "speed": data.get("speed"),
                        "eta": data.get("eta"),
                        "playlist_index": self.last_seen_playlist_index,
                    },
                )
            )
        elif status == "finished":
            self.completed_items += 1
            self.queue.put(
                (
                    "progress_finished",
                    {
                        "title": title,
                        "completed": self.completed_items,
                        "playlist_index": self.last_seen_playlist_index,
                    },
                )
            )

    def stop_download(self):
        self.cancel_requested = True
        self.status_var.set("Parando...")
        self.log_line("Solicitado encerramento do download...")
        self.stop_btn.configure(state="disabled")

    def _update_overall_stats(self):
        total = self.total_items if self.total_items > 0 else max(self.completed_items, 0)
        shown_total = total if total > 0 else "?"
        self.overall_stats_var.set(f"Progresso total: {self.completed_items} concluído(s) de {shown_total}")
        if total > 0:
            self.overall_progress.set(min(100.0, (self.completed_items / total) * 100.0))
        elif self.completed_items > 0:
            self.overall_progress.set(100.0)
        else:
            self.overall_progress.set(0.0)

    def _finalize_worker(self):
        self.worker = None
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")

    def _poll_queue(self):
        try:
            while True:
                kind, msg = self.queue.get_nowait()
                if kind == "log":
                    self.log_line(msg)
                elif kind == "playlist_position":
                    current = msg.get("current") or 0
                    total = msg.get("total") or 0
                    if total and total > self.total_items:
                        self.total_items = total
                        self._update_overall_stats()
                    if current:
                        self.current_item_var.set(f"Item atual: posição {current} da lista")
                elif kind == "analysis_done":
                    self.total_items = msg["count"]
                    self.info_title_var.set(f"Título: {msg['title']}")
                    self.info_count_var.set(f"Itens: {msg['count']}")
                    self.status_var.set("Análise concluída.")
                    self._update_overall_stats()
                    self._finalize_worker()
                    messagebox.showinfo(APP_TITLE, "Análise concluída.")
                elif kind == "progress":
                    playlist_index = msg.get("playlist_index") or self.last_seen_playlist_index or (self.completed_items + 1)
                    self.current_item_var.set(f"Item atual: {playlist_index} - {msg['title']}")
                    self.current_progress.set(min(100.0, float(msg.get("pct") or 0.0)))
                    self.current_stats_var.set(
                        "Progresso do item: "
                        f"{(msg.get('pct') or 0.0):.1f}% | "
                        f"Baixado: {format_bytes(msg.get('downloaded'))} de {format_bytes(msg.get('total'))} | "
                        f"Velocidade: {format_speed(msg.get('speed'))} | ETA: {format_eta(msg.get('eta'))}"
                    )
                elif kind == "progress_finished":
                    self.current_progress.set(100.0)
                    self.current_item_var.set(f"Concluído: {msg['title']}")
                    self.current_stats_var.set("Arquivo finalizado. Aguardando o próximo item...")
                    self._update_overall_stats()
                elif kind == "done":
                    self.current_progress.set(100.0)
                    self.status_var.set(msg)
                    self._update_overall_stats()
                    self._finalize_worker()
                    self.log_line(msg)
                    messagebox.showinfo(APP_TITLE, msg)
                elif kind == "cancelled":
                    self.status_var.set(msg)
                    self._finalize_worker()
                    self.log_line(msg)
                    messagebox.showinfo(APP_TITLE, msg)
                elif kind == "error":
                    self.status_var.set("Erro.")
                    self._finalize_worker()
                    self.log_line(msg)
                    messagebox.showerror(APP_TITLE, msg)
        except queue.Empty:
            pass
        finally:
            self.root.after(120, self._poll_queue)


def main():
    root = tk.Tk()
    try:
        from ctypes import windll

        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    style = ttk.Style()
    try:
        style.theme_use("vista")
    except Exception:
        pass

    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()

