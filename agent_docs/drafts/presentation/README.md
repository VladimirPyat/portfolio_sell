# PPTX workspace (Agents Lab partner pitch)

Тестовый контур правки презентаций. Контент-SSOT пока: `/work/portfolio_sell/data/presentation.md`.  
Индекс выбранных layout’ов: `slides_index.md`.

## Paths

| Path | Role |
|---|---|
| `business-pitch-source.pptx` | полный шаблон (50 слайдов), не перезаписывать |
| `work/etalon-slim.pptx` | 11 отобранных layout’ов из шаблона |
| `work/talk.pptx` | рабочая копия (= slim на старте) |
| `work/history/talk-vNN.pptx` | снепшоты до правок |
| `tools/` | dump / preview / smoke |
| `previews/` | PNG после LibreOffice |

## Logo cosplay (не копировать hislide)

В шаблоне лого — **векторный freeform** (teal-круг + две волнистые «ленты» как негативное пространство), wordmark `BUSINESS` (тёмно-серый) + `PROPOSAL` (teal).

Для Agents Lab — в том же языке, не один-в-один:
- круг того же teal;
- внутри монограмма **A** и **L** негативом / двумя штрихами (вертикаль L + наклон A), без мелких деталей;
- wordmark: `AGENTS` тёмный + `LAB` teal;
- footer на внутренних слайдах заменить так же.

Сделать SVG/PNG отдельно перед массовой подстановкой в footer.

## Stack (без изменений `pyproject.toml` / lockfile)

Рекомендуемый путь (как в старом правиле LCT + skill `pptx-slide-editing`):

```bash
source scripts/dev/env.sh
UV_CACHE_DIR=$PWD/.cache/uv TMPDIR=$PWD/.cache/tmp \
  uv run --offline --no-project --python /usr/bin/python3 --with python-pptx \
  python agent_docs/drafts/presentation/tools/dump_slides.py work/talk.pptx 1
```

Первый раз без `--offline` и с network/`all`, чтобы пакеты легли в `.cache/uv`.  
В project `.venv` **не** ставим — не трогаем lockfile; потом нечего «сносить».

Превью (LibreOffice + pdftoppm, нужен `all` — sandbox ломает profile):

```bash
PREFIX=slide bash agent_docs/drafts/presentation/tools/preview.sh \
  agent_docs/drafts/presentation/work/talk.pptx \
  agent_docs/drafts/presentation/previews 1 50
```

## Smoke (уже прогнан)

1. Текст на слайде 1 → `Agents Lab — smoke test` (важна замена **всех** runs).
2. Удалён последний слайд `Thank you!`.
3. Добавлен слайд «Новый слайд: тест добавления».
4. PNG: `previews/slide-01.png`, `previews/slide-50.png`.

Грабли: naive XML-duplicate слайда даёт `Duplicate name: slideN.xml` — для клонирования нужен аккуратный copy part+rels, не deepcopy shapes на новый layout вслепую.
