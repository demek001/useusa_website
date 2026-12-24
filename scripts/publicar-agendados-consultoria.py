#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Publica posts agendados da consultoria (Raio-X e Dado sem resposta).

Seções:
  raio-x  ->  raio-x/_agendados/<slug>/   publica em /raio-x/<slug>/
  dados   ->  dados/_agendados/<slug>/    publica em /dados/<slug>/

Cada pasta agendada tem index.html (post pronto) e post.json:
  {"slug", "publicar_em", "titulo", "desc", "rotulo", "data_iso", "data_card"}
publicar_em é ISO 8601 com fuso, ex. 2026-12-22T08:00:00-03:00.

Quando publicar_em chega:
  1. move <secao>/_agendados/<slug>/ -> <secao>/<slug>/ (sem o post.json)
  2. insere o card no topo de <ul class="lista"> em <secao>/index.html
  3. adiciona a URL ao sitemap.xml logo abaixo da linha da seção e atualiza o lastmod dela

Rodar da raiz do repositório.
  --dry-run          simula, sem gravar nada
  --agora <ISO>      usa esse instante como "agora" (teste)

Pastas que começam com "_" são ignoradas pelo GitHub Pages (Jekyll): o post só fica
público quando é movido. Post inválido é pulado e listado em invalidos= no GITHUB_OUTPUT.
"""
import html
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone

RAIZ = os.getcwd()
BASE = "https://useusa.com.br"
SITEMAP = os.path.join(RAIZ, "sitemap.xml")
SECOES = ("raio-x", "dados")
CAMPOS = ("slug", "publicar_em", "titulo", "desc", "rotulo", "data_iso", "data_card")
DRY = "--dry-run" in sys.argv
INVALIDOS = []


class PostInvalido(Exception):
    pass


def log(msg):
    print(msg, flush=True)


def ler_iso(valor, nome):
    try:
        d = datetime.fromisoformat(valor)
    except ValueError:
        raise SystemExit(f"ERRO: {nome} inválido: {valor!r}")
    if d.tzinfo is None:
        raise SystemExit(f"ERRO: {nome} sem fuso: {valor!r}")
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


def montar_card(secao, p):
    url = f"/{secao}/{p['slug']}/"
    return (
        f'<li><p class="eyebrow" style="margin:0 0 8px">{e(p["rotulo"])}</p>'
        f'<a class="t" href="{url}">{e(p["titulo"])}</a><p>{e(p["desc"])}</p>'
        f'<p style="font-size:14px;color:#5A5A57">{e(p["data_card"])}</p></li>'
    )


def inserir_no_indice(s, secao, p):
    if f'href="/{secao}/{p["slug"]}/"' in s:
        log("  · card já existe no índice, pulando")
        return s
    ancora = '<ul class="lista">'
    if s.count(ancora) != 1:
        raise SystemExit(f'ERRO: <ul class="lista"> não encontrado (ou repetido) em {secao}/index.html')
    return s.replace(ancora, ancora + montar_card(secao, p), 1)


def inserir_no_sitemap(s, secao, p):
    url_secao = f"{BASE}/{secao}/"
    linha = re.compile(r"(  <url><loc>" + re.escape(url_secao) + r"</loc><lastmod>)[^<]+(</lastmod></url>\n)")
    if len(linha.findall(s)) != 1:
        raise SystemExit(f"ERRO: linha de {url_secao} não encontrada no sitemap.xml")
    loc = f"{url_secao}{p['slug']}/"
    nova = f"  <url><loc>{loc}</loc><lastmod>{p['data_iso']}</lastmod></url>\n"
    if f"<loc>{loc}</loc>" in s:
        log("  · sitemap já contém a URL, pulando")
        nova = ""
    return linha.sub(lambda m: m.group(1) + p["data_iso"] + m.group(2) + nova, s, count=1)


def validar(secao, slug):
    pasta = os.path.join(RAIZ, secao, "_agendados", slug)
    try:
        p = json.load(open(os.path.join(pasta, "post.json"), encoding="utf-8"))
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
    try:
        p["_quando"] = ler_iso(p["publicar_em"], "publicar_em")
    except SystemExit as erro:
        raise PostInvalido(str(erro).removeprefix("ERRO: "))
    p["_secao"] = secao
    return p


def carregar(secao, slug):
    if not os.path.isfile(os.path.join(RAIZ, secao, "_agendados", slug, "post.json")):
        return None
    try:
        return validar(secao, slug)
    except PostInvalido as erro:
        log(f"ERRO: {secao}/{slug}: {erro}")
        INVALIDOS.append(f"{secao}/{slug}")
        return None


def publicar():
    log(f"Agora: {AGORA.isoformat()}" + (" (dry-run)" if DRY else ""))
    todos = []
    for secao in SECOES:
        fila = os.path.join(RAIZ, secao, "_agendados")
        if os.path.isdir(fila):
            todos += [p for p in (carregar(secao, s) for s in sorted(os.listdir(fila))) if p]
    pendentes = sorted((p for p in todos if p["_quando"] <= AGORA), key=lambda p: p["_quando"])
    for p in todos:
        if p not in pendentes:
            log(f"Na fila: {p['_secao']}/{p['slug']} ({p['publicar_em']})")
    if not pendentes:
        log("Nenhum post para publicar agora.")
        return []

    indices = {}
    sm = open(SITEMAP, encoding="utf-8").read()
    for p in pendentes:  # do mais antigo ao mais novo: o mais novo fica no topo
        secao = p["_secao"]
        log(f"Publicando: {secao}/{p['slug']} (agendado para {p['publicar_em']})")
        if os.path.exists(os.path.join(RAIZ, secao, p["slug"])):
            raise SystemExit(f"ERRO: {secao}/{p['slug']}/ já existe")
        if secao not in indices:
            indices[secao] = open(os.path.join(RAIZ, secao, "index.html"), encoding="utf-8").read()
        indices[secao] = inserir_no_indice(indices[secao], secao, p)
        sm = inserir_no_sitemap(sm, secao, p)

    if DRY:
        log("dry-run: nada gravado")
        return []

    for p in pendentes:
        origem = os.path.join(RAIZ, p["_secao"], "_agendados", p["slug"])
        os.remove(os.path.join(origem, "post.json"))
        shutil.move(origem, os.path.join(RAIZ, p["_secao"], p["slug"]))
        log(f"  · publicado em /{p['_secao']}/{p['slug']}/")
    for secao, s in indices.items():
        open(os.path.join(RAIZ, secao, "index.html"), "w", encoding="utf-8").write(s)
    open(SITEMAP, "w", encoding="utf-8").write(sm)
    return [f"{p['_secao']}/{p['slug']}" for p in pendentes]


def main():
    publicados = publicar()
    if INVALIDOS:
        log(f"Posts inválidos na fila (não publicados): {', '.join(INVALIDOS)}")
    saida = os.environ.get("GITHUB_OUTPUT")
    if saida:
        with open(saida, "a") as f:
            f.write(f"invalidos={', '.join(INVALIDOS)}\n")
            if publicados:
                f.write(f"publicados={', '.join(publicados)}\n")
                f.write("houve_publicacao=true\n")


if __name__ == "__main__":
    main()
