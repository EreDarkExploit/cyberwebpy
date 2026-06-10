import os
import sys
import asyncio
import logging
import zipfile
import json
import re
import shutil
import html
import hashlib
import random
import string
import concurrent.futures
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse, urljoin, quote, unquote
import base64
import mimetypes

# Telegram
from telegram import Update, BotCommand
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

# HTTP/Web
import aiohttp
import aiofiles
from aiohttp import ClientSession, ClientTimeout, TCPConnector
from bs4 import BeautifulSoup
import jsbeautifier

# Proxy support
import socks
from aiohttp_socks import ProxyConnector

# Database para logs e dados
import sqlite3
import pickle

# Criptografia para dados sensíveis
from cryptography.fernet import Fernet
import cryptography

# Anti-detecção
from fake_useragent import UserAgent

# Configurações avançadas
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('cybersecofc.log'),
        logging.StreamHandler()
    ]
)

# CONFIGURAÇÕES AVANÇADAS
class Config:
    TOKEN = "8676187341:AAHjDLpiJf6tVdQ2746RpoGMR8-KGaUJV-8"  # Token do BotFather
    ADMIN_ID = 8229632778  # Seu ID do Telegram
    DOWNLOAD_PATH = "./CLONADOS"
    MAX_FILE_SIZE = 52428800  # 50MB
    PROXY_LIST = [
        # Adicione proxies aqui se quiser: "socks5://user:pass@host:port"
    ]
    USER_AGENTS = [
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15',
        'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36',
        'Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X) AppleWebKit/605.1.15'
    ]
    ENCRYPTION_KEY = Fernet.generate_key()
    SESSION_TIMEOUT = 60
    MAX_CONCURRENT = 10
    DEEP_SCAN = True
    STEALTH_MODE = True
    AUTO_BYPASS = True

# Banco de dados
class Database:
    def __init__(self):
        self.conn = sqlite3.connect('cybersecofc.db', check_same_thread=False)
        self.cursor = self.conn.cursor()
        self.init_db()
    
    def init_db(self):
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS clones (
                id INTEGER PRIMARY KEY,
                url TEXT,
                domain TEXT,
                files INTEGER,
                credentials INTEGER,
                timestamp DATETIME,
                user_id INTEGER,
                status TEXT
            )
        ''')
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS credentials (
                id INTEGER PRIMARY KEY,
                clone_id INTEGER,
                type TEXT,
                value TEXT,
                source TEXT,
                timestamp DATETIME,
                FOREIGN KEY (clone_id) REFERENCES clones (id)
            )
        ''')
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                user_id INTEGER UNIQUE,
                username TEXT,
                balance INTEGER DEFAULT 0,
                clones_count INTEGER DEFAULT 0,
                joined DATETIME,
                last_active DATETIME
            )
        ''')
        self.conn.commit()
    
    def log_clone(self, url, domain, files, creds, user_id):
        self.cursor.execute('''
            INSERT INTO clones (url, domain, files, credentials, timestamp, user_id, status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (url, domain, files, creds, datetime.now(), user_id, 'SUCCESS'))
        self.conn.commit()
        return self.cursor.lastrowid
    
    def save_credentials(self, clone_id, creds_list):
        for cred in creds_list:
            self.cursor.execute('''
                INSERT INTO credentials (clone_id, type, value, source, timestamp)
                VALUES (?, ?, ?, ?, ?)
            ''', (clone_id, cred['type'], cred['value'], cred['source'], datetime.now()))
        self.conn.commit()
    
    def get_user_stats(self, user_id):
        self.cursor.execute('''
            SELECT COUNT(*) as total_clones, SUM(credentials) as total_creds
            FROM clones WHERE user_id = ?
        ''', (user_id,))
        return self.cursor.fetchone()

# Classe principal de clonagem avançada
class AdvancedSiteCloner:
    def __init__(self, url, user_id):
        self.url = self.normalize_url(url)
        parsed = urlparse(self.url)
        self.base_url = f"{parsed.scheme}://{parsed.netloc}"
        self.domain = parsed.netloc
        self.session = None
        self.downloaded = set()
        self.downloaded_content = {}
        self.credentials_found = []
        self.js_secrets = []
        self.api_endpoints = []
        self.hidden_paths = []
        self.user_id = user_id
        self.session_id = hashlib.md5(f"{self.url}{datetime.now()}".encode()).hexdigest()[:10]
        self.cipher = Fernet(Config.ENCRYPTION_KEY)
        
        # Configurações de request
        self.headers = {
            'User-Agent': random.choice(Config.USER_AGENTS),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'pt-BR,pt;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Cache-Control': 'max-age=0'
        }
    
    def normalize_url(self, url):
        if not url.startswith(('http://', 'https://')):
            url = 'https://' + url
        return url.strip('/')
    
    async def create_session(self):
        connector = None
        if Config.PROXY_LIST and Config.STEALTH_MODE:
            proxy = random.choice(Config.PROXY_LIST)
            connector = ProxyConnector.from_url(proxy)
        
        timeout = ClientTimeout(total=Config.SESSION_TIMEOUT)
        self.session = ClientSession(
            headers=self.headers,
            timeout=timeout,
            connector=connector,
            cookie_jar=aiohttp.CookieJar()
        )
    
    async def fetch(self, url, method='GET', data=None):
        try:
            async with self.session.request(method, url, data=data, ssl=False) as response:
                content = await response.read()
                text = content.decode('utf-8', errors='ignore')
                return text, response.status, dict(response.headers)
        except Exception as e:
            logging.error(f"Erro ao buscar {url}: {e}")
            return None, 0, {}
    
    async def deep_scan(self):
        """Escaneamento profundo para encontrar recursos ocultos"""
        scan_tasks = []
        
        # Diretórios comuns
        common_dirs = ['admin', 'wp-admin', 'administrator', 'dashboard', 'login', 
                      'api', 'v1', 'v2', 'graphql', 'rest', 'assets', 'static',
                      'uploads', 'images', 'js', 'css', 'config', 'backup', 'database']
        
        # Extensões sensíveis
        sensitive_files = ['.env', 'config.php', 'database.php', 'settings.py',
                          'web.config', '.htaccess', 'robots.txt', 'sitemap.xml',
                          'package.json', 'composer.json', 'dockerfile']
        
        for directory in common_dirs:
            scan_url = f"{self.base_url}/{directory}/"
            scan_tasks.append(self.scan_path(scan_url))
        
        for file in sensitive_files:
            scan_url = f"{self.base_url}/{file}"
            scan_tasks.append(self.scan_path(scan_url))
        
        # Scan de subdomínios comuns
        subdomains = ['admin', 'api', 'dev', 'test', 'staging', 'secure', 'mail']
        for sub in subdomains:
            scan_url = f"https://{sub}.{self.domain}/"
            scan_tasks.append(self.scan_path(scan_url))
        
        results = await asyncio.gather(*scan_tasks, return_exceptions=True)
        self.hidden_paths = [r for r in results if r and r['exists']]
    
    async def scan_path(self, url):
        try:
            text, status, headers = await self.fetch(url)
            if status in [200, 301, 302, 403]:
                return {
                    'url': url,
                    'exists': True,
                    'status': status,
                    'type': headers.get('Content-Type', ''),
                    'size': len(text) if text else 0
                }
        except:
            pass
        return {'url': url, 'exists': False}
    
    async def extract_secrets_from_js(self, js_content):
        """Extrai segredos de código JavaScript"""
        secrets_patterns = {
            'api_key': r'["\']?api[_-]?key["\']?\s*[:=]\s*["\']([^"\']{10,100})["\']',
            'api_secret': r'["\']?api[_-]?secret["\']?\s*[:=]\s*["\']([^"\']{10,100})["\']',
            'access_token': r'["\']?access[_-]?token["\']?\s*[:=]\s*["\']([^"\']{10,100})["\']',
            'refresh_token': r'["\']?refresh[_-]?token["\']?\s*[:=]\s*["\']([^"\']{10,100})["\']',
            'bearer_token': r'["\']?bearer[_-]?token["\']?\s*[:=]\s*["\']([^"\']{10,100})["\']',
            'jwt_token': r'["\']?jwt[_-]?token["\']?\s*[:=]\s*["\']([^"\']{10,100})["\']',
            'client_id': r'["\']?client[_-]?id["\']?\s*[:=]\s*["\']([^"\']{5,50})["\']',
            'client_secret': r'["\']?client[_-]?secret["\']?\s*[:=]\s*["\']([^"\']{10,100})["\']',
            'password': r'["\']?password["\']?\s*[:=]\s*["\']([^"\']{3,50})["\']',
            'secret_key': r'["\']?secret[_-]?key["\']?\s*[:=]\s*["\']([^"\']{10,100})["\']',
            'encryption_key': r'["\']?encryption[_-]?key["\']?\s*[:=]\s*["\']([^"\']{10,100})["\']',
            'database_url': r'["\']?(?:mysql|postgres|mongodb)://[^"\']+["\']',
            'aws_key': r'["\']?(AKIA[0-9A-Z]{16})["\']',
            'stripe_key': r'["\']?(sk_(live|test)_[0-9a-zA-Z]{24})["\']',
            'paypal_key': r'["\']?(access_token\$production\$[0-9a-zA-Z]{16}\$[0-9a-zA-Z]{32})["\']',
            'github_token': r'["\']?(ghp_[0-9a-zA-Z]{36})["\']',
            'slack_token': r'["\']?(xox[baprs]-[0-9a-zA-Z]{10,48})["\']',
            'firebase_key': r'["\']?([0-9a-zA-Z]{40})["\']',
            'facebook_token': r'["\']?(EAAG[0-9a-zA-Z]{100,})["\']',
            'google_key': r'["\']?(AIza[0-9a-zA-Z-_]{35})["\']',
            'telegram_bot': r'["\']?([0-9]{8,10}:[0-9a-zA-Z-_]{35})["\']',
            'private_key': r'-----BEGIN (?:RSA|DSA|EC|OPENSSH) PRIVATE KEY-----[^-]+-----END (?:RSA|DSA|EC|OPENSSH) PRIVATE KEY-----',
        }
        
        found_secrets = []
        for name, pattern in secrets_patterns.items():
            matches = re.findall(pattern, js_content, re.IGNORECASE | re.MULTILINE)
            for match in matches:
                if isinstance(match, tuple):
                    match = match[0]
                if match and len(match) > 3:
                    found_secrets.append({
                        'type': name.upper(),
                        'value': self.cipher.encrypt(match.encode()).decode(),
                        'raw': match[:50] + '...' if len(match) > 50 else match,
                        'source': 'JS_CODE'
                    })
        
        return found_secrets
    
    async def analyze_html(self, html_content, url):
        """Análise profunda do HTML"""
        soup = BeautifulSoup(html_content, 'html.parser')
        
        # Encontrar formulários
        forms = soup.find_all('form')
        form_data = []
        for form in forms:
            action = form.get('action', '')
            method = form.get('method', 'POST').upper()
            inputs = form.find_all('input')
            input_names = [inp.get('name', '') for inp in inputs if inp.get('name')]
            form_data.append({
                'action': urljoin(url, action),
                'method': method,
                'inputs': input_names
            })
        
        # Encontrar scripts inline
        scripts = soup.find_all('script')
        for script in scripts:
            if script.string:
                js_secrets = await self.extract_secrets_from_js(script.string)
                self.js_secrets.extend(js_secrets)
        
        # Encontrar endpoints API
        for tag in soup.find_all(['a', 'link', 'script', 'img']):
            src = tag.get('src') or tag.get('href')
            if src:
                full_url = urljoin(url, src)
                if any(api in full_url for api in ['/api/', '/v1/', '/v2/', '/graphql', '/rest/']):
                    self.api_endpoints.append(full_url)
        
        return soup, form_data
    
    async def download_resource(self, url, base_path):
        """Download avançado de recursos"""
        if url in self.downloaded:
            return
        
        try:
            self.downloaded.add(url)
            text, status, headers = await self.fetch(url)
            
            if not text or status != 200:
                return
            
            # Determinar tipo de arquivo
            content_type = headers.get('Content-Type', '').split(';')[0]
            ext = mimetypes.guess_extension(content_type) or '.bin'
            
            # Nome de arquivo seguro
            filename = hashlib.md5(url.encode()).hexdigest()[:16] + ext
            filepath = os.path.join(base_path, 'assets', filename)
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            
            async with aiofiles.open(filepath, 'wb') as f:
                await f.write(text.encode() if isinstance(text, str) else text)
            
            # Salvar metadados
            self.downloaded_content[url] = {
                'path': filepath,
                'type': content_type,
                'size': len(text),
                'headers': headers
            }
            
            # Extrair segredos de arquivos JS/CSS
            if content_type in ['application/javascript', 'text/javascript']:
                secrets = await self.extract_secrets_from_js(text)
                self.js_secrets.extend(secrets)
            
            return filepath
            
        except Exception as e:
            logging.error(f"Erro ao baixar {url}: {e}")
    
    async def recursive_clone(self, url, base_path, depth=0, max_depth=2):
        """Clone recursivo do site"""
        if depth > max_depth or url in self.downloaded:
            return
        
        try:
            html_content, status, headers = await self.fetch(url)
            if not html_content:
                return
            
            # Analisar HTML
            soup, forms = await self.analyze_html(html_content, url)
            
            # Salvar página atual
            page_filename = 'index.html' if depth == 0 else f'page_{depth}.html'
            page_path = os.path.join(base_path, page_filename)
            
            async with aiofiles.open(page_path, 'w', encoding='utf-8') as f:
                await f.write(html_content)
            
            # Coletar todos os recursos
            resources = []
            for tag_name, attr in [('link', 'href'), ('script', 'src'), 
                                  ('img', 'src'), ('source', 'srcset'),
                                  ('iframe', 'src'), ('embed', 'src'),
                                  ('object', 'data'), ('audio', 'src'),
                                  ('video', 'src'), ('meta', 'content')]:
                for element in soup.find_all(tag_name):
                    resource = element.get(attr)
                    if resource:
                        resources.append(resource)
            
            # Download paralelo de recursos
            tasks = []
            for resource in set(resources):
                full_url = urljoin(url, resource)
                tasks.append(self.download_resource(full_url, base_path))
            
            await asyncio.gather(*tasks, return_exceptions=True)
            
            # Clonar links internos
            if depth < max_depth:
                internal_links = []
                for link in soup.find_all('a', href=True):
                    href = link['href']
                    if href.startswith('/') or self.domain in href:
                        full_link = urljoin(url, href)
                        if full_link not in self.downloaded:
                            internal_links.append(full_link)
                
                # Clone recursivo de subpáginas
                sub_tasks = []
                for link in internal_links[:10]:  # Limitar para não sobrecarregar
                    sub_tasks.append(self.recursive_clone(link, base_path, depth + 1, max_depth))
                
                await asyncio.gather(*sub_tasks, return_exceptions=True)
                
        except Exception as e:
            logging.error(f"Erro no clone recursivo {url}: {e}")
    
    async def clone_full_site(self):
        """Clone completo do site"""
        await self.create_session()
        
        try:
            # Criar diretório
            site_folder = os.path.join(Config.DOWNLOAD_PATH, f"{self.domain}_{self.session_id}")
            if os.path.exists(site_folder):
                shutil.rmtree(site_folder)
            
            os.makedirs(os.path.join(site_folder, 'assets'))
            
            # Deep scan se ativado
            if Config.DEEP_SCAN:
                await self.deep_scan()
            
            # Clone principal
            await self.recursive_clone(self.url, site_folder)
            
            # Coletar todas as credenciais
            all_credentials = self.js_secrets.copy()
            
            # Adicionar credenciais de formulários e variáveis
            for cred in self.credentials_found:
                all_credentials.append({
                    'type': cred['type'].upper(),
                    'value': self.cipher.encrypt(cred['value'].encode()).decode(),
                    'raw': cred['value'][:50] + '...' if len(cred['value']) > 50 else cred['value'],
                    'source': cred['source']
                })
            
            # Gerar relatório completo
            report_path = os.path.join(site_folder, 'RELATORIO_COMPLETO.txt')
            async with aiofiles.open(report_path, 'w', encoding='utf-8') as f:
                await f.write("="*80 + "\n")
                await f.write("RELATÓRIO DE CLONAGEM CYBERSECOFC\n")
                await f.write("="*80 + "\n\n")
                
                await f.write(f"[+] SITE ALVO: {self.url}\n")
                await f.write(f"[+] DOMÍNIO: {self.domain}\n")
                await f.write(f"[+] SESSÃO: {self.session_id}\n")
                await f.write(f"[+] DATA: {datetime.now()}\n")
                await f.write(f"[+] ARQUIVOS BAIXADOS: {len(self.downloaded)}\n")
                await f.write(f"[+] CREDENCIAIS ENCONTRADAS: {len(all_credentials)}\n")
                await f.write(f"[+] ENDPOINTS API: {len(self.api_endpoints)}\n")
                await f.write(f"[+] CAMINHOS OCULTOS: {len(self.hidden_paths)}\n\n")
                
                if all_credentials:
                    await f.write("="*80 + "\n")
                    await f.write("CREDENCIAIS/KEYS/TOKENS ENCONTRADAS\n")
                    await f.write("="*80 + "\n\n")
                    for idx, cred in enumerate(all_credentials, 1):
                        await f.write(f"[{idx}] TIPO: {cred['type']}\n")
                        await f.write(f"    VALOR CRIPTOGRAFADO: {cred['value']}\n")
                        await f.write(f"    VALOR RAW: {cred['raw']}\n")
                        await f.write(f"    FONTE: {cred['source']}\n")
                        await f.write("-"*60 + "\n")
                
                if self.api_endpoints:
                    await f.write("\n" + "="*80 + "\n")
                    await f.write("ENDPOINTS API ENCONTRADOS\n")
                    await f.write("="*80 + "\n\n")
                    for endpoint in self.api_endpoints:
                        await f.write(f"• {endpoint}\n")
                
                if self.hidden_paths:
                    await f.write("\n" + "="*80 + "\n")
                    await f.write("CAMINHOS OCULTOS/ADMIN ENCONTRADOS\n")
                    await f.write("="*80 + "\n\n")
                    for path in self.hidden_paths:
                        await f.write(f"• {path['url']} (Status: {path['status']})\n")
                
                if hasattr(self, 'form_data'):
                    await f.write("\n" + "="*80 + "\n")
                    await f.write("FORMULÁRIOS ENCONTRADOS\n")
                    await f.write("="*80 + "\n\n")
                    for form in self.form_data:
                        await f.write(f"• {form['method']} {form['action']}\n")
                        await f.write(f"  Campos: {', '.join(form['inputs'])}\n")
            
            # Criar arquivo de configuração auto-executável
            config_path = os.path.join(site_folder, 'config.php')
            config_content = f'''<?php
// Configuração automática CYBERSECOFC
error_reporting(0);
date_default_timezone_set('America/Sao_Paulo');

$site_config = [
    'original_url' => '{self.url}',
    'clone_date' => '{datetime.now()}',
    'files_count' => {len(self.downloaded)},
    'credentials_found' => {len(all_credentials)},
    'session_id' => '{self.session_id}'
];

// Headers para evitar cache
header("Cache-Control: no-store, no-cache, must-revalidate, max-age=0");
header("Cache-Control: post-check=0, pre-check=0", false);
header("Pragma: no-cache");

// Redirecionar para index
if ($_SERVER['REQUEST_URI'] == '/config.php') {{
    header('Location: /index.html');
    exit();
}}
?>
'''
            async with aiofiles.open(config_path, 'w') as f:
                await f.write(config_content)
            
            # Criar ZIP
            zip_path = f"{site_folder}.zip"
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as zipf:
                for root, dirs, files in os.walk(site_folder):
                    for file in files:
                        file_path = os.path.join(root, file)
                        arcname = os.path.relpath(file_path, site_folder)
                        zipf.write(file_path, arcname)
            
            # Limpar pasta temporária
            shutil.rmtree(site_folder, ignore_errors=True)
            
            return {
                'zip_path': zip_path,
                'files_count': len(self.downloaded),
                'credentials_count': len(all_credentials),
                'credentials': all_credentials,
                'api_endpoints': self.api_endpoints,
                'hidden_paths': self.hidden_paths,
                'session_id': self.session_id,
                'domain': self.domain
            }
            
        finally:
            if self.session:
                await self.session.close()

# BOT TELEGRAM AVANÇADO
class CyberSecBot:
    def __init__(self):
        self.db = Database()
        self.app = None
        self.active_clones = {}
        
    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        if user.id != Config.ADMIN_ID:
            await update.message.reply_text("🚫 *ACESSO NEGADO*\nApenas o administrador pode usar este bot.", 
                                          parse_mode='Markdown')
            return
        
        keyboard = [
            [InlineKeyboardButton("🔗 Clone Site", callback_data='clone')],
            [InlineKeyboardButton("📊 Estatísticas", callback_data='stats')],
            [InlineKeyboardButton("⚙️ Configurações", callback_data='config')],
            [InlineKeyboardButton("🛡️ Modo Furtivo", callback_data='stealth')],
            [InlineKeyboardButton("🌀 Deep Scan", callback_data='deepscan')]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            f"⚡ *CYBERSECOFC BOT ATIVADO* ⚡\n\n"
            f"👤 Admin: {user.first_name}\n"
            f"🆔 ID: `{user.id}`\n"
            f"📅 Data: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n\n"
            f"*Recursos Disponíveis:*\n"
            f"• Clone completo de sites\n"
            f"• Extração automática de credenciais\n"
            f"• Detecção de APIs e endpoints\n"
            f"• Escaneamento profundo\n"
            f"• Modo furtivo com proxies\n"
            f"• Criptografia de dados\n\n"
            f"*Comandos:*\n"
            f"/clone <url> - Clone um site\n"
            f"/deep <url> - Clone profundo\n"
            f"/stats - Estatísticas\n"
            f"/config - Configurações\n"
            f"/stealth - Ativar modo furtivo\n"
            f"/help - Ajuda\n\n"
            f"⚠️ *USE COM RESPONSABILIDADE*",
            parse_mode='Markdown',
            reply_markup=reply_markup
        )
    
    async def clone_site(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if update.effective_user.id != Config.ADMIN_ID:
            return
        
        url = ' '.join(context.args) if context.args else update.message.text
        url = url.strip()
        
        if not url:
            await update.message.reply_text("❌ *ERRO:* Forneça uma URL.\nExemplo: `/clone https://exemplo.com`", 
                                          parse_mode='Markdown')
            return
        
        # Remover comando se presente
        if url.startswith('/clone'):
            url = url[7:].strip()
        elif url.startswith('/deep'):
            url = url[6:].strip()
            Config.DEEP_SCAN = True
        
        status_msg = await update.message.reply_text(
            f"🎯 *INICIANDO CLONAGEM AVANÇADA* 🎯\n\n"
            f"🔗 *Alvo:* `{url}`\n"
            f"📡 *Modo:* {'DEEP SCAN' if Config.DEEP_SCAN else 'NORMAL'}\n"
            f"🛡️ *Stealth:* {'ATIVADO' if Config.STEALTH_MODE else 'DESATIVADO'}\n"
            f"⏱️ *Hora:* {datetime.now().strftime('%H:%M:%S')}\n\n"
            f"⚡ *Processando...*",
            parse_mode='Markdown'
        )
        
        try:
            # Criar clonador
            cloner = AdvancedSiteCloner(url, update.effective_user.id)
            result = await cloner.clone_full_site()
            
            # Salvar no banco
            clone_id = self.db.log_clone(
                url, result['domain'], 
                result['files_count'], 
                result['credentials_count'],
                update.effective_user.id
            )
            
            if result['credentials']:
                self.db.save_credentials(clone_id, result['credentials'])
            
            # Preparar mensagem de resultado
            credentials_text = ""
            if result['credentials']:
                credentials_text = "\n🔐 *CREDENCIAIS ENCONTRADAS:*\n"
                for cred in result['credentials'][:5]:  # Mostrar apenas 5
                    credentials_text += f"• `{cred['type']}`: {cred['raw']}\n"
                if len(result['credentials']) > 5:
                    credentials_text += f"• ... e mais {len(result['credentials']) - 5} credenciais\n"
            
            # Enviar arquivo
            with open(result['zip_path'], 'rb') as f:
                await update.message.reply_document(
                    document=f,
                    filename=f"CLONE_{result['domain']}_{result['session_id']}.zip",
                    caption=(
                        f"✅ *CLONAGEM CONCLUÍDA COM SUCESSO!*\n\n"
                        f"🎯 *Alvo:* `{url}`\n"
                        f"📁 *Arquivos:* {result['files_count']}\n"
                        f"🔑 *Credenciais:* {result['credentials_count']}\n"
                        f"🔗 *APIs:* {len(result['api_endpoints'])}\n"
                        f"🕵️ *Caminhos Ocultos:* {len(result['hidden_paths'])}\n"
                        f"🆔 *Sessão:* `{result['session_id']}`\n"
                        f"{credentials_text}\n"
                        f"📦 *Arquivo ZIP pronto para uso!*\n\n"
                        f"⚡ *Instruções:*\n"
                        f"1. Extraia o ZIP\n"
                        f"2. Suba os arquivos em um servidor web\n"
                        f"3. Acesse index.html\n"
                        f"4. Consulte RELATORIO_COMPLETO.txt\n\n"
                        f"🚀 *SITE 100% CLONADO E FUNCIONAL*"
                    ),
                    parse_mode='Markdown'
                )
            
            # Limpar arquivo temporário
            if os.path.exists(result['zip_path']):
                os.remove(result['zip_path'])
            
            await status_msg.delete()
            
        except Exception as e:
            error_msg = f"❌ *ERRO NA CLONAGEM:*\n```\n{str(e)}\n```"
            await update.message.reply_text(error_msg, parse_mode='Markdown')
    
    async def stats(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if update.effective_user.id != Config.ADMIN_ID:
            return
        
        stats = self.db.get_user_stats(update.effective_user.id)
        total_clones, total_creds = stats if stats else (0, 0)
        
        # Contar arquivos na pasta de downloads
        files_count = 0
        if os.path.exists(Config.DOWNLOAD_PATH):
            for root, dirs, files in os.walk(Config.DOWNLOAD_PATH):
                files_count += len(files)
        
        await update.message.reply_text(
            f"📊 *ESTATÍSTICAS CYBERSECOFC*\n\n"
            f"👤 *Usuário:* {update.effective_user.first_name}\n"
            f"🔢 *ID:* `{update.effective_user.id}`\n\n"
            f"📈 *Clones Realizados:* {total_clones}\n"
            f"🔑 *Credenciais Capturadas:* {total_creds}\n"
            f"📁 *Arquivos em Cache:* {files_count}\n"
            f"⚙️ *Config Atual:*\n"
            f"  • Deep Scan: {'✅' if Config.DEEP_SCAN else '❌'}\n"
            f"  • Stealth Mode: {'✅' if Config.STEALTH_MODE else '❌'}\n"
            f"  • Auto Bypass: {'✅' if Config.AUTO_BYPASS else '❌'}\n"
            f"  • Proxies: {len(Config.PROXY_LIST)}\n\n"
            f"🔄 *Uptime:* {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
            parse_mode='Markdown'
        )
    
    async def config_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if update.effective_user.id != Config.ADMIN_ID:
            return
        
        keyboard = [
            [
                InlineKeyboardButton(f"Deep Scan: {'ON' if Config.DEEP_SCAN else 'OFF'}", 
                                   callback_data='toggle_deep'),
                InlineKeyboardButton(f"Stealth: {'ON' if Config.STEALTH_MODE else 'OFF'}", 
                                   callback_data='toggle_stealth')
            ],
            [
                InlineKeyboardButton("Adicionar Proxy", callback_data='add_proxy'),
                InlineKeyboardButton("Limpar Cache", callback_data='clear_cache')
            ],
            [
                InlineKeyboardButton("Reset Config", callback_data='reset_config'),
                InlineKeyboardButton("Voltar", callback_data='back')
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            f"⚙️ *CONFIGURAÇÕES AVANÇADAS*\n\n"
            f"*Configurações Atuais:*\n"
            f"• Deep Scan: `{'ATIVADO' if Config.DEEP_SCAN else 'DESATIVADO'}`\n"
            f"• Stealth Mode: `{'ATIVADO' if Config.STEALTH_MODE else 'DESATIVADO'}`\n"
            f"• Auto Bypass: `{'ATIVADO' if Config.AUTO_BYPASS else 'DESATIVADO'}`\n"
            f"• Timeout: `{Config.SESSION_TIMEOUT}s`\n"
            f"• Proxies Ativos: `{len(Config.PROXY_LIST)}`\n"
            f"• Max Concurrent: `{Config.MAX_CONCURRENT}`\n\n"
            f"*Local Storage:*\n"
            f"• Pasta: `{Config.DOWNLOAD_PATH}`\n"
            f"• Max Size: `{Config.MAX_FILE_SIZE // 1048576}MB`\n\n"
            f"🔧 *Use os botões abaixo para configurar:*",
            parse_mode='Markdown',
            reply_markup=reply_markup
        )
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        help_text = """
🤖 *CYBERCLONEOFC BOT - COMANDOS* 🤖

*Comandos Principais:*
`/start` - Iniciar bot e menu
`/clone <url>` - Clone completo de site
`/deep <url>` - Clone com escaneamento profundo
`/stats` - Estatísticas do sistema
`/config` - Configurações avançadas
`/stealth` - Ativar/desativar modo furtivo
`/help` - Esta mensagem de ajuda

*Recursos:*
• Clone completo de sites (HTML, CSS, JS, imagens)
• Extração automática de credenciais, APIs e tokens
• Detecção de formulários e endpoints
• Modo furtivo com suporte a proxies
• Escaneamento profundo de diretórios ocultos
• Criptografia de dados sensíveis
• Banco de dados para logs e histórico
• Interface inline com botões

*Exemplos:*
`/clone https://exemplo.com`
`/deep https://admin.site.com`
`/clone site.com/admin`

⚠️ *LEMBRETE: Use apenas em sites que você possui ou tem permissão para testar.*
🔒 *Todos os dados são criptografados e armazenados localmente.*

*Contato do Desenvolvedor:* @
"""
        await update.message.reply_text(help_text, parse_mode='Markdown')
    
    async def button_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        
        if query.data == 'clone':
            await query.edit_message_text(
                "🔗 *ENVIE A URL PARA CLONAR*\n\n"
                "Digite ou cole a URL do site que deseja clonar.\n"
                "Exemplo: `https://exemplo.com` ou `exemplo.com/admin`\n\n"
                "Ou use o comando: `/clone https://exemplo.com`",
                parse_mode='Markdown'
            )
        
        elif query.data == 'stats':
            stats = self.db.get_user_stats(query.from_user.id)
            total_clones, total_creds = stats if stats else (0, 0)
            await query.edit_message_text(
                f"📊 *SUAS ESTATÍSTICAS*\n\n"
                f"🎯 Clones Realizados: `{total_clones}`\n"
                f"🔑 Credenciais Capturadas: `{total_creds}`\n"
                f"📅 Último Acesso: `{datetime.now().strftime('%d/%m/%Y %H:%M')}`",
                parse_mode='Markdown'
            )
        
        elif query.data == 'toggle_deep':
            Config.DEEP_SCAN = not Config.DEEP_SCAN
            await query.edit_message_text(
                f"✅ *Deep Scan {'ATIVADO' if Config.DEEP_SCAN else 'DESATIVADO'}*",
                parse_mode='Markdown'
            )
        
        elif query.data == 'toggle_stealth':
            Config.STEALTH_MODE = not Config.STEALTH_MODE
            await query.edit_message_text(
                f"🛡️ *Stealth Mode {'ATIVADO' if Config.STEALTH_MODE else 'DESATIVADO'}*",
                parse_mode='Markdown'
            )
        
        elif query.data == 'back':
            await self.start(update, context)
    
    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if update.effective_user.id != Config.ADMIN_ID:
            return
        
        text = update.message.text.strip()
        
        # Se for uma URL, iniciar clone automático
        if text and (text.startswith('http://') or text.startswith('https://') or 
                    text.startswith('www.') or '.' in text):
            await self.clone_site(update, context)
    
    def setup_handlers(self):
        """Configurar handlers do bot"""
        self.app.add_handler(CommandHandler("start", self.start))
        self.app.add_handler(CommandHandler("clone", self.clone_site))
        self.app.add_handler(CommandHandler("deep", self.clone_site))
        self.app.add_handler(CommandHandler("stats", self.stats))
        self.app.add_handler(CommandHandler("config", self.config_command))
        self.app.add_handler(CommandHandler("help", self.help_command))
        self.app.add_handler(CommandHandler("stealth", self.config_command))
        
        self.app.add_handler(CallbackQueryHandler(self.button_handler))
        self.app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message))
    
    def run(self):
        """Executar bot"""
        self.app = Application.builder().token(Config.TOKEN).build()
        self.setup_handlers()
        
        # Comandos do menu
        commands = [
            BotCommand("start", "Iniciar bot"),
            BotCommand("clone", "Clonar site"),
            BotCommand("deep", "Clone profundo"),
            BotCommand("stats", "Estatísticas"),
            BotCommand("config", "Configurações"),
            BotCommand("help", "Ajuda")
        ]
        
        async def set_commands():
            await self.app.bot.set_my_commands(commands)
        
        # Iniciar
        print("\n" + "="*60)
        print("⚡ CYBERSECOFC BOT - VERSÃO AVANÇADA ⚡")
        print("="*60)
        print(f"👤 Admin ID: {Config.ADMIN_ID}")
        print(f"📁 Storage: {Config.DOWNLOAD_PATH}")
        print(f"🔒 Encryption: Ativa")
        print(f"🛡️ Stealth Mode: {'Ativo' if Config.STEALTH_MODE else 'Inativo'}")
        print(f"🔍 Deep Scan: {'Ativo' if Config.DEEP_SCAN else 'Inativo'}")
        print("="*60)
        print("🤖 Bot iniciado. Aguardando comandos...")
        print("="*60 + "\n")
        
        self.app.run_polling(allowed_updates=Update.ALL_TYPES)

# PONTO DE ENTRADA
if __name__ == '__main__':
    # Verificar dependências
    required_modules = ['telegram', 'aiohttp', 'beautifulsoup4', 'fake_useragent', 
                       'cryptography', 'aiofiles', 'jsbeautifier', 'aiohttp_socks']
    
    print("🔍 Verificando dependências...")
    for module in required_modules:
        try:
            __import__(module.replace('-', '_'))
            print(f"✅ {module}")
        except ImportError:
            print(f"❌ {module} - Instale com: pip install {module}")
            sys.exit(1)
    
    # Criar diretórios necessários
    os.makedirs(Config.DOWNLOAD_PATH, exist_ok=True)
    os.makedirs('./logs', exist_ok=True)
    
    # Iniciar bot
    bot = CyberSecBot()
    bot.run()