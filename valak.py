"""
Painel "VALAK" – Toolkit de Rede & Utilidades (uso ético)

ATENÇÃO: Ferramenta para fins educativos e de diagnóstico em ambientes próprios/permitidos.
Não use para violar leis, termos de serviço ou políticas de rede. Você é responsável pelo uso.

Login padrão:
    usuário: valak
    senha:   valak
"""

# ===================== Imports =====================
import sys, os, json, re, threading, platform, socket, subprocess, time
from datetime import datetime, timezone
from urllib.parse import urlparse
try:
    import requests
except Exception:
    from tkinter import messagebox, Tk
    r = Tk(); r.withdraw()
    messagebox.showerror(
        "Dependência ausente",
        "O módulo 'requests' é necessário. Instale com:\n\n    pip install requests"
    )
    sys.exit(1)

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext, filedialog

# ===================== Config App =====================
APP_TITLE = "VALAK"
APP_USER = "valak"
APP_PASS = "valak"
TRANSPARENCY = 0.93  # 0.0 totalmente transparente / 1.0 opaco
BRAND_TEXT = "VALAK"
BRAND_COLOR_1 = "#ff2a2a"
BRAND_COLOR_2 = "#ffffff"

# ===================== Sons (suaves) =====================
def _beep_soft():
    """Beep curto e suave (cross-platform, com fallbacks)."""
    try:
        if platform.system() == "Windows":
            import winsound
            winsound.Beep(440, 90)   # freq 440Hz, 90ms
        elif platform.system() == "Darwin":
            # macOS: usar 'afplay' com bip rápido (seno sintetizado não nativo)
            os.system("printf '\\a'")  # campainha do terminal (suave)
        else:
            # Linux: tenta sox (play). Se não houver, usa '\a'
            # Requer: sudo apt install sox
            _ = os.system("play -nq -t alsa synth 0.09 sine 440 >/dev/null 2>&1")
            if _ != 0:
                os.system("printf '\\a'")
    except Exception:
        pass  # sem som se falhar

SOUND_ENABLED = True

def ping_sound():
    if SOUND_ENABLED:
        threading.Thread(target=_beep_soft, daemon=True).start()

# ===================== Tema =====================
def set_dark_transparent(root: tk.Tk):
    root.configure(bg="#000000")
    try:
        root.attributes("-alpha", TRANSPARENCY)
    except Exception:
        pass
    style = ttk.Style()
    try:
        style.theme_use("clam")
    except Exception:
        pass
    style.configure("TFrame", background="#000000")
    style.configure("TNotebook", background="#000000", borderwidth=0)
    style.configure("TNotebook.Tab", background="#111111", foreground="#dddddd", padding=6)
    style.map("TNotebook.Tab", background=[("selected", "#1b1b1b")])
    style.configure("TLabel", background="#000000", foreground="#eeeeee")
    style.configure("TButton", background="#1e1e1e", foreground="#ffffff", padding=8)
    style.map("TButton", background=[("active", "#2a2a2a")])
    style.configure("TEntry", fieldbackground="#101010", foreground="#ffffff", insertcolor="white")

# ===================== Utilidades Gerais =====================
def normalize_host(value: str) -> str:
    v = value.strip()
    if not v:
        return v
    if "://" in v:
        v = urlparse(v).netloc or v
    return v.strip("/")

def safe_json_dumps(data) -> str:
    try:
        return json.dumps(data, ensure_ascii=False, indent=2)
    except Exception:
        return str(data)

def write_output(widget: scrolledtext.ScrolledText, text: str):
    widget.configure(state="normal")
    widget.delete("1.0", tk.END)
    widget.insert(tk.END, text if text.endswith("\n") else text + "\n")
    widget.see(tk.END)
    widget.configure(state="normal")

def append_output(widget: scrolledtext.ScrolledText, text: str):
    widget.configure(state="normal")
    widget.insert(tk.END, text if text.endswith("\n") else text + "\n")
    widget.see(tk.END)

def save_text_dialog(content: str, default_name="resultado.txt"):
    fname = filedialog.asksaveasfilename(
        defaultextension=".txt",
        initialfile=default_name,
        filetypes=[("Texto", "*.txt"), ("JSON", "*.json"), ("Todos", "*.*")]
    )
    if fname:
        with open(fname, "w", encoding="utf-8") as f:
            f.write(content)
        messagebox.showinfo("Salvar", f"Arquivo salvo em:\n{fname}")

# ===================== Ferramentas OSINT (públicas) =====================
def osint_whois(domain: str):
    """RDAP domain whois básico (rdap.org)."""
    domain = normalize_host(domain)
    if not domain:
        return {"erro": "Informe um domínio (ex: exemplo.com)."}
    url = f"https://rdap.org/domain/{domain}"
    r = requests.get(url, timeout=15)
    if r.status_code != 200:
        return {"erro": f"RDAP retornou {r.status_code}", "url": url}
    return r.json()

def osint_dns(domain: str, rrtype: str = "A"):
    """Consulta DNS via dns.google (tipos: A, AAAA, CNAME, MX, TXT)."""
    domain = normalize_host(domain)
    if not domain:
        return {"erro": "Informe um domínio."}
    url = f"https://dns.google/resolve?name={domain}&type={rrtype}"
    r = requests.get(url, timeout=15)
    if r.status_code != 200:
        return {"erro": f"DNS API {r.status_code}", "url": url}
    return r.json()

def osint_reverse_dns(ip: str):
    """Reverse DNS simples (socket e fallback dns.google)."""
    ip = ip.strip()
    if not ip:
        return {"erro": "Informe um IP."}
    try:
        host, aliases, addrs = socket.gethostbyaddr(ip)
        return {"ptr": host, "aliases": aliases, "addresses": addrs}
    except Exception:
        # fallback dns.google
        url = f"https://dns.google/resolve?name={'.'.join(ip.split('.')[::-1])}.in-addr.arpa&type=PTR"
        r = requests.get(url, timeout=15)
        if r.status_code != 200:
            return {"erro": "Reverse DNS indisponível"}
        return r.json()

def osint_geoip(ip: str):
    """GeoIP pública (ip-api.com)."""
    ip = ip.strip()
    if not ip:
        return {"erro": "Informe um IP."}
    url = f"http://ip-api.com/json/{ip}?fields=status,message,continent,country,regionName,city,zip,lat,lon,isp,org,as,query"
    r = requests.get(url, timeout=15)
    return r.json()

def osint_headers(url_or_host: str):
    """HEAD para extrair cabeçalhos HTTP."""
    host = url_or_host.strip()
    if not host:
        return {"erro": "Informe URL completa (ex: https://exemplo.com)."}
    if not host.startswith("http"):
        host = "https://" + host
    try:
        r = requests.head(host, timeout=15, allow_redirects=True)
        return {"url_final": r.url, "status": r.status_code, "headers": dict(r.headers)}
    except Exception as e:
        return {"erro": str(e)}

def osint_wayback(url_or_host: str):
    """Último snapshot disponível da Wayback Machine."""
    host = url_or_host.strip()
    if not host:
        return {"erro": "Informe um domínio/URL."}
    if not host.startswith("http"):
        host = "http://" + host
    api = "http://archive.org/wayback/available"
    r = requests.get(api, params={"url": host}, timeout=15)
    return r.json()

def osint_robots(domain: str):
    """Busca robots.txt."""
    domain = normalize_host(domain)
    if not domain:
        return {"erro": "Informe um domínio."}
    for scheme in ("https://", "http://"):
        try:
            url = scheme + domain + "/robots.txt"
            r = requests.get(url, timeout=15)
            if r.status_code == 200 and r.text.strip():
                return {"url": url, "conteudo": r.text}
        except Exception:
            pass
    return {"erro": "robots.txt não encontrado."}

def osint_ssllabs(domain: str, start=True):
    """
    Consulta o Qualys SSL Labs API (pode demorar).
    start=True tenta iniciar/usar análise existente.
    """
    domain = normalize_host(domain)
    if not domain:
        return {"erro": "Informe um domínio."}
    base = "https://api.ssllabs.com/api/v3/analyze"
    params = {"host": domain, "publish": "off", "fromCache": "on" if not start else "off", "all": "done"}
    r = requests.get(base, params=params, timeout=30)
    data = r.json() if r.ok else {"erro": f"SSL Labs HTTP {r.status_code}"}
    return data

def osint_username_check(username: str):
    """Verifica existência de username em sites públicos (HEAD/GET)."""
    username = username.strip()
    if not username:
        return {"erro": "Informe um nome de usuário."}
    targets = {
        "GitHub": f"https://github.com/{username}",
        "Reddit": f"https://www.reddit.com/user/{username}",
        "X/Twitter": f"https://x.com/{username}",
    }
    out = {}
    for site, url in targets.items():
        try:
            # Alguns sites bloqueiam HEAD -> usar GET leve
            r = requests.get(url, timeout=15, allow_redirects=True, headers={"User-Agent":"Mozilla/5.0"})
            out[site] = "existe" if r.status_code == 200 else f"inconclusivo ({r.status_code})"
        except Exception as e:
            out[site] = f"erro: {e}"
    return {"username": username, "resultado": out}

def osint_email_check(email: str):
    """
    Validação básica de e-mail + MX lookup via dns.google.
    Não consulta serviços privados nem dados pessoais.
    """
    email = email.strip()
    if not email:
        return {"erro": "Informe um e-mail."}
    regex = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"
    sintaxe_ok = bool(re.match(regex, email))
    dominio = email.split("@")[-1] if "@" in email else ""
    mx = {}
    if dominio:
        try:
            r = requests.get(f"https://dns.google/resolve?name={dominio}&type=MX", timeout=15)
            mx = r.json()
        except Exception as e:
            mx = {"erro": str(e)}
    return {"email": email, "sintaxe_valida": sintaxe_ok, "mx": mx}

# ===================== Janela Principal =====================
class ValakApp(ttk.Frame):
    def __init__(self, master: tk.Tk):
        super().__init__(master)
        self.master = master
        set_dark_transparent(master)
        master.title(APP_TITLE)
        master.geometry("1100x760")
        master.minsize(1000, 680)

        # Marca de fundo animada
        self.brand = tk.Label(master, text=BRAND_TEXT, font=("Segoe UI", 92, "bold"),
                              fg=BRAND_COLOR_1, bg="#000000")
        self.brand.place(relx=0.5, rely=0.18, anchor="center")
        self._pulse_state = True
        self._animate_brand()

        # Topo
        title = ttk.Label(self, text=APP_TITLE, font=("Segoe UI", 26, "bold"), foreground=BRAND_COLOR_1)
        title.pack(pady=(10, 0))
        subtitle = ttk.Label(self, text="Toolkit de Rede & OSINT – Uso ético apenas", font=("Segoe UI", 11))
        subtitle.pack(pady=(0, 12))

        # Notebook
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.tab_osint = ttk.Frame(self.nb)
        self.tab_rede  = ttk.Frame(self.nb)
        self.tab_utils = ttk.Frame(self.nb)
        self.tab_creditos = ttk.Frame(self.nb)

        self.nb.add(self.tab_osint, text="OSINT")
        self.nb.add(self.tab_rede,  text="Rede")
        self.nb.add(self.tab_utils, text="Utilidades")
        self.nb.add(self.tab_creditos, text="Créditos")

        self._build_osint(self.tab_osint)
        self._build_rede(self.tab_rede)
        self._build_utils(self.tab_utils)
        self._build_creditos(self.tab_creditos)

        # Rodapé
        self.status = ttk.Label(self, text="Pronto.", anchor="w")
        self.status.pack(side=tk.BOTTOM, fill=tk.X, pady=2)
        self._tick_clock()

        self.pack(fill=tk.BOTH, expand=True)
        ping_sound()

    def _animate_brand(self):
        # alterna cor para efeito "pulso"
        self._pulse_state = not self._pulse_state
        self.brand.config(fg=BRAND_COLOR_1 if self._pulse_state else BRAND_COLOR_2)
        self.master.after(600, self._animate_brand)

    def _tick_clock(self):
        now = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        self.status.config(text=f"Pronto | {now}")
        self.after(1000, self._tick_clock)

    # ---------------- OSINT ----------------
    def _build_osint(self, frame: ttk.Frame):
        # Entrada
        frm = ttk.Frame(frame); frm.pack(fill=tk.X, padx=6, pady=6)
        ttk.Label(frm, text="Entrada (domínio/IP/URL/e-mail/username):").pack(anchor="w")
        self.osint_entry = ttk.Entry(frm)
        self.osint_entry.pack(fill=tk.X, pady=4)

        # Botões (10 ferramentas)
        grid = ttk.Frame(frame); grid.pack(padx=6, pady=6)
        buttons = [
            ("WHOIS (RDAP)",         self._act_whois),
            ("DNS A",                lambda: self._act_dns("A")),
            ("DNS AAAA",             lambda: self._act_dns("AAAA")),
            ("DNS CNAME",            lambda: self._act_dns("CNAME")),
            ("DNS MX",               lambda: self._act_dns("MX")),
            ("Reverse DNS",          self._act_rev),
            ("GeoIP",                self._act_geoip),
            ("HTTP Headers",         self._act_headers),
            ("Wayback Snapshot",     self._act_wayback),
            ("robots.txt",           self._act_robots),
        ]
        buttons2 = [
            ("SSL Labs (host)",      self._act_ssllabs),
            ("Username Check",       self._act_username),
            ("E-mail Check + MX",    self._act_email),
        ]

        # Primeira linha: 10 principais
        for i, (label, cmd) in enumerate(buttons):
            b = ttk.Button(grid, text=label, command=cmd)
            b.grid(row=i//2, column=i%2, padx=4, pady=4, sticky="ew")

        # Segunda linha: complementares
        sep = ttk.Separator(frame, orient="horizontal"); sep.pack(fill=tk.X, padx=6, pady=(6,6))
        grid2 = ttk.Frame(frame); grid2.pack(padx=6, pady=6)
        for i, (label, cmd) in enumerate(buttons2):
            b = ttk.Button(grid2, text=label, command=cmd)
            b.grid(row=0, column=i, padx=4, pady=4, sticky="ew")

        # Saída
        self.osint_out = scrolledtext.ScrolledText(frame, height=18, bg="#000000", fg="#ffffff")
        self.osint_out.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        # Ações extras
        frm_actions = ttk.Frame(frame); frm_actions.pack(fill=tk.X, padx=6, pady=(0,8))
        ttk.Button(frm_actions, text="Salvar Resultado", command=lambda: save_text_dialog(self.osint_out.get("1.0", tk.END), "osint.txt")).pack(side=tk.LEFT, padx=4)
        self.sound_var = tk.BooleanVar(value=SOUND_ENABLED)
        def toggle_sound():
            global SOUND_ENABLED
            SOUND_ENABLED = self.sound_var.get()
            ping_sound()
        ttk.Checkbutton(frm_actions, text="Sons suaves", variable=self.sound_var, command=toggle_sound).pack(side=tk.LEFT, padx=8)

    # OSINT Actions
    def _get_entry(self): return self.osint_entry.get().strip()

    def _act_whois(self):
        ping_sound()
        d = osint_whois(self._get_entry())
        write_output(self.osint_out, safe_json_dumps(d))

    def _act_dns(self, rrtype: str):
        ping_sound()
        d = osint_dns(self._get_entry(), rrtype)
        write_output(self.osint_out, safe_json_dumps(d))

    def _act_rev(self):
        ping_sound()
        d = osint_reverse_dns(self._get_entry())
        write_output(self.osint_out, safe_json_dumps(d))

    def _act_geoip(self):
        ping_sound()
        d = osint_geoip(self._get_entry())
        write_output(self.osint_out, safe_json_dumps(d))

    def _act_headers(self):
        ping_sound()
        d = osint_headers(self._get_entry())
        write_output(self.osint_out, safe_json_dumps(d))

    def _act_wayback(self):
        ping_sound()
        d = osint_wayback(self._get_entry())
        write_output(self.osint_out, safe_json_dumps(d))

    def _act_robots(self):
        ping_sound()
        d = osint_robots(self._get_entry())
        if isinstance(d, dict) and "conteudo" in d:
            write_output(self.osint_out, f"# {d.get('url')}\n\n{d['conteudo']}")
        else:
            write_output(self.osint_out, safe_json_dumps(d))

    def _act_ssllabs(self):
        ping_sound()
        write_output(self.osint_out, "Iniciando consulta ao SSL Labs (pode levar alguns minutos)...")
        def run():
            try:
                data = osint_ssllabs(self._get_entry(), start=True)
                write_output(self.osint_out, safe_json_dumps(data))
            except Exception as e:
                write_output(self.osint_out, f"Erro: {e}")
        threading.Thread(target=run, daemon=True).start()

    def _act_username(self):
        ping_sound()
        d = osint_username_check(self._get_entry())
        write_output(self.osint_out, safe_json_dumps(d))

    def _act_email(self):
        ping_sound()
        d = osint_email_check(self._get_entry())
        write_output(self.osint_out, safe_json_dumps(d))

    # ---------------- Rede ----------------
    def _build_rede(self, frame: ttk.Frame):
        frm = ttk.Frame(frame); frm.pack(fill=tk.X, padx=6, pady=6)
        ttk.Label(frm, text="Host/IP/URL:").pack(anchor="w")
        self.net_entry = ttk.Entry(frm); self.net_entry.pack(fill=tk.X, pady=4)

        self.net_out = scrolledtext.ScrolledText(frame, height=18, bg="#000000", fg="#ffffff")
        self.net_out.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        btns = ttk.Frame(frame); btns.pack(pady=6)
        ttk.Button(btns, text="Ping (4 pacotes)", command=self._net_ping).grid(row=0, column=0, padx=4, pady=4)
        ttk.Button(btns, text="Checar Porta (host:porta)", command=self._net_port).grid(row=0, column=1, padx=4, pady=4)
        ttk.Button(btns, text="Salvar Saída", command=lambda: save_text_dialog(self.net_out.get("1.0", tk.END), "rede.txt")).grid(row=0, column=2, padx=4, pady=4)

    def _net_ping(self):
        ping_sound()
        host = self.net_entry.get().strip()
        if not host:
            messagebox.showwarning("Ping", "Informe o host.")
            return
        cmd = ["ping", "-c", "4", host] if platform.system() != "Windows" else ["ping", host]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            write_output(self.net_out, r.stdout or r.stderr)
        except Exception as e:
            write_output(self.net_out, f"Erro: {e}")

    def _net_port(self):
        ping_sound()
        target = self.net_entry.get().strip().split(":")
        if len(target) != 2:
            messagebox.showwarning("Formato", "Use HOST:PORTA")
            return
        host, port = target[0], int(target[1])
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(3)
            result = s.connect_ex((host, port))
            s.close()
            write_output(self.net_out, f"Porta {port} em {host} {'ABERTA' if result == 0 else 'fechada'}")
        except Exception as e:
            write_output(self.net_out, f"Erro: {e}")

    # ---------------- Utilidades ----------------
    def _build_utils(self, frame: ttk.Frame):
        lbl = ttk.Label(frame, text="Utilidades rápidas")
        lbl.pack(pady=(8, 0))

        grid = ttk.Frame(frame); grid.pack(pady=8)
        ttk.Button(grid, text="Salvar nota...", command=lambda: save_text_dialog("", "nota.txt")).grid(row=0, column=0, padx=4, pady=4)
        ttk.Button(grid, text="Copiar texto de saída OSINT", command=self._copy_osint).grid(row=0, column=1, padx=4, pady=4)
        ttk.Button(grid, text="Silenciar/Ativar sons", command=self._toggle_sound).grid(row=0, column=2, padx=4, pady=4)

        self.utils_out = scrolledtext.ScrolledText(frame, height=12, bg="#000000", fg="#ffffff")
        self.utils_out.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        self.utils_out.insert(tk.END,
            "Dica: use este painel somente com autorização.\n"
            "Ferramentas integram fontes públicas (RDAP, dns.google, ip-api, Wayback, SSL Labs).\n"
        )

    def _copy_osint(self):
        ping_sound()
        try:
            text = self.osint_out.get("1.0", tk.END)
            self.clipboard_clear()
            self.clipboard_append(text)
            messagebox.showinfo("Copiar", "Resultado OSINT copiado para a área de transferência.")
        except Exception as e:
            messagebox.showerror("Copiar", str(e))

    def _toggle_sound(self):
        global SOUND_ENABLED
        SOUND_ENABLED = not SOUND_ENABLED
        state = "ativados" if SOUND_ENABLED else "silenciados"
        ping_sound()
        append_output(self.utils_out, f"Sons {state}.")

    # ---------------- Créditos ----------------
    def _build_creditos(self, frame: ttk.Frame):
        txt = (
            "🔒 VALAK – Toolkit de Rede & OSINT (uso ético)\n\n"
            "Consultas públicas: RDAP, dns.google, ip-api.com, archive.org, Qualys SSL Labs.\n"
            "Use apenas com autorização. Você é responsável pelo uso.\n"
        )
        ttk.Label(frame, text=txt, justify="left").pack(pady=30)

# ===================== Login =====================
class LoginWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        set_dark_transparent(self)
        self.title("Login – VALAK")
        self.geometry("420x280")
        self.resizable(False, False)

        # Logo/background
        self.brand = tk.Label(self, text=BRAND_TEXT, font=("Segoe UI", 48, "bold"),
                              fg=BRAND_COLOR_1, bg="#000000")
        self.brand.place(relx=0.5, rely=0.22, anchor="center")

        # Form
        container = ttk.Frame(self); container.pack(pady=(110, 10), padx=20, fill=tk.X)
        ttk.Label(container, text="Usuário").pack(anchor="w")
        self.user_var = tk.StringVar()
        ttk.Entry(container, textvariable=self.user_var).pack(fill=tk.X, pady=(0,8))

        ttk.Label(container, text="Senha").pack(anchor="w")
        self.pass_var = tk.StringVar()
        ttk.Entry(container, textvariable=self.pass_var, show="*").pack(fill=tk.X)

        ttk.Button(self, text="Entrar", command=self._check).pack(pady=12)
        ping_sound()

    def _check(self):
        if self.user_var.get() == APP_USER and self.pass_var.get() == APP_PASS:
            ping_sound()
            self.destroy()
            root = tk.Tk()
            ValakApp(root)
            root.mainloop()
        else:
            ping_sound()
            messagebox.showerror("Login", "Credenciais inválidas.")

# ===================== Main =====================
if __name__ == "__main__":
    LoginWindow().mainloop()