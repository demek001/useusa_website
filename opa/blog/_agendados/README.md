# Posts agendados do blog do Opa

Cada post fica numa pasta `opa/blog/_agendados/<slug>/` com dois arquivos:

- `index.html`: o post pronto, igual aos publicados (canonical já em `https://useusa.com.br/opa/blog/<slug>/`).
- `post.json`: dados da fila e do card.

Pastas que começam com `_` são ignoradas pelo GitHub Pages (Jekyll): o post só fica público quando é movido.

## Modelo

Para um post novo, copie `_modelo/` para `_agendados/<slug>/` e troque os `{{...}}`. O modelo já traz o cabeçalho, o rodapé com "Para outros profissionais" e o JSON-LD do artigo. A pasta `_modelo` não tem `post.json`, então o script nunca a publica.

Na publicação, o script garante o bloco "Para outros profissionais" no rodapé: se faltar, ele insere antes de `</footer>`. Post sem `</footer>` (ou com mais de um) é tratado como inválido e não sai.

## post.json

```json
{
  "slug": "agenda-dezembro-lotada",
  "publicar_em": "2026-12-12T15:00:00-03:00",
  "titulo": "Agenda de dezembro lotada: como encaixar todo mundo sem furar horário",
  "desc": "Resumo que aparece no card (1 ou 2 frases).",
  "img": "agenda-dezembro.svg",
  "alt": "Ilustração: descrição da capa",
  "data_iso": "2026-12-12",
  "data_card": "12 de dezembro de 2026",
  "read": "4 min de leitura"
}
```

| Campo | Regra |
|---|---|
| `slug` | Igual ao nome da pasta. Minúsculas, números e hífen. Vira `/opa/blog/<slug>/`. |
| `publicar_em` | ISO 8601 **com fuso** (`-03:00` para Brasília). Publica na primeira rodada a partir desse horário. |
| `titulo`, `desc` | Texto puro (sem HTML). Vão para o card do índice. |
| `img` | Arquivo em `opa/blog/img/` (800×420). Precisa existir. |
| `alt` | Texto alternativo da capa no card. |
| `data_iso` | `AAAA-MM-DD`. Vira o `lastmod` no sitemap (do post e de `/opa/blog/`). |
| `data_card` | Data por extenso no card, ex. `12 de dezembro de 2026`. |
| `read` | Tempo de leitura, ex. `4 min de leitura`. |

Todos os campos são obrigatórios. Na publicação, o `post.json` é apagado e a pasta vai para `opa/blog/<slug>/`.

## Quando publica

O workflow `.github/workflows/publicar-posts-opa.yml` roda toda hora, no minuto 23 (UTC); publica o que tiver `publicar_em` vencido. O GitHub pode atrasar o agendamento em alguns minutos.
Um post com `publicar_em` às 15:00 (Brasília) sai na rodada das 15h23, em média. Rodada com post vencido abre um PR, faz squash merge na `main` e o Pages publica. Rodada sem nada vencido termina sem branch e sem PR.

Para rodar na hora: Actions → "Publicar posts agendados (Opa)" → Run workflow (marque `dry_run` para só simular).

## Testar localmente

```
python3 scripts/publicar-agendados-opa.py --dry-run --agora 2026-12-12T15:00:00-03:00
```
