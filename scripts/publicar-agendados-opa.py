#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Publica posts agendados do blog do Opa.

Lê opa/blog/_agendados/<slug>/post.json. Para cada post cujo publicar_em
(ISO 8601 com fuso, ex. 2026-12-12T15:00:00-03:00) já chegou:
  1. move opa/blog/_agendados/<slug>/ -> opa/blog/<slug>/ (sem o post.json)
  2. insere o card no topo de <ul class="lista-posts"> em opa/blog/index.html
  2b. garante o rodapé "Para outros profissionais" no index.html do post
      (insere antes de </footer> se faltar; post sem </footer> é inválido)
  3. adiciona a URL ao sitemap.xml logo abaixo de /opa/blog/ (lastmod = data_iso)
     e atualiza o lastmod de /opa/blog/

Rodar da raiz do repositório.
  --dry-run          simula, sem gravar nada
  --agora <ISO>      usa esse instante como "agora" (teste), ex. 2026-12-12T15:00:00-03:00

Post com post.json inválido é pulado (log "ERRO: <slug>: <motivo>") e listado em
invalidos= no GITHUB_OUTPUT; os outros seguem. Erro no índice, no sitemap ou
pasta de destino já existente para tudo.
"""
import html
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone

RAIZ = os.getcwd()
BLOG = os.path.join(RAIZ, "opa", "blog")
AGENDADOS = os.path.join(BLOG, "_agendados")
BLOG_INDEX = os.path.join(BLOG, "index.html")
SITEMAP = os.path.join(RAIZ, "sitemap.xml")
BASE = "https://useusa.com.br"
URL_BLOG = f"{BASE}/opa/blog/"
RODAPE_PROFISSOES = (
    '<p>Para outros profissionais: <a href="/opa/salao-de-beleza/">Salão de beleza</a> · '
    '<a href="/opa/estetica/">Estética</a> · <a href="/opa/personal-trainer/">Personal trainer</a> · '
    '<a href="/opa/manicure/">Manicure</a></p>'
)
CAMPOS = ("slug", "publicar_em", "titulo", "desc", "img", "alt", "data_iso", "data_card", "read")

DRY = "--dry-run" in sys.argv


def log(msg):
    print(msg, flush=True)


def ler_iso(valor, nome):
    try:
        d = datetime.fromisoformat(valor)
    except ValueError:
        raise SystemExit(f"ERRO: {nome} inválido: {valor!r}")
    if d.tzinfo is None:
        raise SystemExit(f"ERRO: {nome} sem fuso: {valor!r} (use ex. 2026-12-12T15:00:00-03:00)")
    return d


if "--agora" in sys.argv:
    i = sys.argv.index("--agora")
    if i + 1 >= len(sys.argv):
        raise SystemExit("ERRO: --agora precisa de um valor ISO com fuso")
    AGORA = ler_iso(sys.argv[i + 1], "--agora")
else:
    AGORA = datetime.now(timezone.utc)


def e(txt):
    return html.escape(txt, quote=True)


def montar_card(p):
    url = f"/opa/blog/{p['slug']}/"
    return (
        f'<li><a href="{url}"><img src="/opa/blog/img/{e(p["img"])}" width="800" height="420" '
        f'alt="{e(p["alt"])}" loading="lazy"></a><a class="titulo" href="{url}">{e(p["titulo"])}</a>'
        f'<p>{e(p["desc"])}</p><p class="meta-post" style="margin:.3rem 0 0">'
        f'Equipe Opa · {e(p["data_card"])} · {e(p["read"])}</p></li>'
    )


def inserir_no_indice(s, p):
    if f'href="/opa/blog/{p["slug"]}/"' in s:
        log("  · card já existe no índice, pulando")
        return s
    ancora = '<ul class="lista-posts">'
    if s.count(ancora) != 1:
        raise SystemExit('ERRO: <ul class="lista-posts"> não encontrado (ou repetido) em opa/blog/index.html')
    return s.replace(ancora, ancora + "\n" + montar_card(p), 1)


def inserir_no_sitemap(s, p):
    linha_blog = re.compile(
        r"(  <url><loc>" + re.escape(URL_BLOG) + r"</loc><lastmod>)[^<]+(</lastmod></url>\n)"
    )
    if len(linha_blog.findall(s)) != 1:
        raise SystemExit(f"ERRO: linha de {URL_BLOG} não encontrada no sitemap.xml")
    loc = f"{URL_BLOG}{p['slug']}/"
    nova = f"  <url><loc>{loc}</loc><lastmod>{p['data_iso']}</lastmod></url>\n"
    if f"<loc>{loc}</loc>" in s:
        log("  · sitemap já contém a URL, pulando")
        nova = ""
    return linha_blog.sub(lambda m: m.group(1) + p["data_iso"] + m.group(2) + nova, s, count=1)


def com_rodape(s):
    """index.html do post com o bloco "Para outros profissionais" no rodapé (idempotente)."""
    if "Para outros profissionais" in s:
        return s
    if s.count("</footer>") != 1:
        raise PostInvalido("index.html sem </footer> (ou com mais de um)")
    return s.replace("</footer>", RODAPE_PROFISSOES + "</footer>", 1)


INVALIDOS = []


class PostInvalido(Exception):
    pass


def validar(slug):
    pasta = os.path.join(AGENDADOS, slug)
    meta = os.path.join(pasta, "post.json")
    try:
        p = json.load(open(meta, encoding="utf-8"))
    except (ValueError, UnicodeDecodeError) as erro:
        raise PostInvalido(f"post.json não é JSON válido ({erro})")
    if not isinstance(p, dict):
        raise PostInvalido("post.json não é um objeto JSON")
    faltando = [c for c in CAMPOS if not isinstance(p.get(c), str) or not p.get(c).strip()]
    if faltando:
        raise PostInvalido(f"post.json sem {', '.join(faltando)}")
    if p["slug"] != slug:
        raise PostInvalido(f"slug {p['slug']!r} não bate com a pasta")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise PostInvalido("slug inválido (use minúsculas, números e hífen)")
    if not os.path.isfile(os.path.join(pasta, "index.html")):
        raise PostInvalido("index.html não existe")
    com_rodape(open(os.path.join(pasta, "index.html"), encoding="utf-8").read())
    if not os.path.isfile(os.path.join(BLOG, "img", p["img"])):
        raise PostInvalido(f"capa opa/blog/img/{p['img']} não existe")
    try:
        p["_quando"] = ler_iso(p["publicar_em"], "publicar_em")
    except SystemExit as erro:
        raise PostInvalido(str(erro).removeprefix("ERRO: "))
    return p


def carregar(slug):
    """Post válido -> dict. Sem post.json -> None. Inválido -> loga, guarda e retorna None."""
    if not os.path.isfile(os.path.join(AGENDADOS, slug, "post.json")):
        return None
    try:
        return validar(slug)
    except PostInvalido as erro:
        log(f"ERRO: {slug}: {erro}")
        INVALIDOS.append(slug)
        return None


def gravar_saida(publicados):
    saida = os.environ.get("GITHUB_OUTPUT")
    if not saida:
        return
    with open(saida, "a") as f:
        f.write(f"invalidos={', '.join(INVALIDOS)}\n")
        if publicados:
            f.write(f"publicados={', '.join(publicados)}\n")
            f.write("houve_publicacao=true\n")


def main():
    publicados = publicar()
    if INVALIDOS:
        log(f"Posts inválidos na fila (não publicados): {', '.join(INVALIDOS)}")
    gravar_saida(publicados)


def publicar():
    """Publica os posts na hora. Retorna os slugs publicados (vazio em dry-run)."""
    log(f"Agora: {AGORA.isoformat()}" + (" (dry-run)" if DRY else ""))
    if not os.path.isdir(AGENDADOS):
        log("Nada agendado.")
        return []

    todos = [p for p in (carregar(s) for s in sorted(os.listdir(AGENDADOS))) if p]
    pendentes = sorted((p for p in todos if p["_quando"] <= AGORA), key=lambda p: p["_quando"])
    for p in todos:
        if p not in pendentes:
            log(f"Na fila: {p['slug']} ({p['publicar_em']})")

    if not pendentes:
        log("Nenhum post para publicar agora.")
        return []

    idx = open(BLOG_INDEX, encoding="utf-8").read()
    sm = open(SITEMAP, encoding="utf-8").read()
    for p in pendentes:  # do mais antigo ao mais novo: o mais novo fica no topo
        log(f"Publicando: {p['slug']} (agendado para {p['publicar_em']})")
        if os.path.exists(os.path.join(BLOG, p["slug"])):
            raise SystemExit(f"ERRO: opa/blog/{p['slug']}/ já existe")
        idx = inserir_no_indice(idx, p)
        sm = inserir_no_sitemap(sm, p)
        log(f"  · card: {montar_card(p)}")

    if DRY:
        log("dry-run: nada gravado")
        return []

    for p in pendentes:
        origem = os.path.join(AGENDADOS, p["slug"])
        os.remove(os.path.join(origem, "post.json"))  # não publicar o json
        pagina = os.path.join(origem, "index.html")
        antes = open(pagina, encoding="utf-8").read()
        depois = com_rodape(antes)
        if depois != antes:
            open(pagina, "w", encoding="utf-8", newline="").write(depois)
            log("  · rodapé \"Para outros profissionais\" incluído")
        shutil.move(origem, os.path.join(BLOG, p["slug"]))
        log(f"  · publicado em /opa/blog/{p['slug']}/")
    open(BLOG_INDEX, "w", encoding="utf-8").write(idx)
    open(SITEMAP, "w", encoding="utf-8").write(sm)

    return [p["slug"] for p in pendentes]


if __name__ == "__main__":
    main()
