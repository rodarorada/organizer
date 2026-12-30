import re
import math
import time
import os
import subprocess
from datetime import datetime, timedelta

NEGATION_TOKENS = {
    "не", "ни", "нет", "отмена", "передумал", "передумала", "вряд", "ли",
    "бесполезно", "забить", "забудь", "исключить", "кроме", "без", "отменить",
    "прекратить", "бросить", "хватит", "нельзя", "запрещено", "отказ"
}

# Фразы с "не", которые на самом деле означают ТРЕБОВАНИЕ, а не отказ
FALSE_NEGATION_PHRASES = [
    r"\bне\s+менее\b", r"\bне\s+меньше\b", r"\bне\s+более\b", r"\bне\s+больше\b",
    r"\bне\s+забыть\b", r"\bне\s+забудь\b", r"\bне\s+позже\b", r"\bне\s+откладывая\b"
]

SUBJUNCTIVE_MARKERS = {"бы", "б", "если", "кабы", "хотелось", "мечтаю", "возможно", "может"}

OBLIGATION_VERBS = {
    "надо", "нужно", "необходимо", "следует", "должен", "должна", "обязан",
    "придется", "придётся", "предстоит", "требуется", "пора", "важно", "критично"
}

ACTION_STEMS = {
    "реш", "сдел", "выуч", "напис", "прочит", "куп", "подготов", "сда", "провер",
    "настро", "установ", "собр", "почин", "исправ", "созда", "разработ", "запуст",
    "позвон", "отправ", "заказ", "повтор", "выполн", "заверш", "оформ", "убр",
    "помы", "приготов", "нарису", "смонтир", "протестир", "оптимизир", "изуч",
    "ответ", "привед", "объясн", "докаж", "опиш", "найд", "укаж", "состав",
    "выпиш", "проанализир", "сравн", "перевед", "подчеркн", "вычисл", "рассчит",
    "постро", "охарактериз", "раскр", "перескаж", "заполн", "подключ", "активир", "сход"
}

KNOWLEDGE_MARKERS = {
    "теорем", "формул", "правил", "определен", "конспект", "список", "заметк",
    "иде", "мысл", "цитат", "рецепт", "инструкц", "схем", "таблиц", "характеристик",
    "параграф", "глав", "сюжет", "лор", "механик", "концепц", "вывод", "доказательств"
}

URGENCY_WEIGHTS = {
    "срочно": 8, "горит": 10, "критично": 9, "экзамен": 7, "контрольная": 6,
    "дедлайн": 6, "обязательно": 5, "важно": 5, "немедленно": 9, "сегодня": 6,
    "завтра": 4, "потом": -2, "несрочно": -3, "когда-нибудь": -4, "неспеша": -2, "спеша": -2
}

CONTEXT_TAGS_MAP = {
    "@дом": {"убр", "помы", "приготов", "дома", "квартир", "комнат", "посуд", "стирк"},
    "@пк": {"код", "программ", "скрипт", "игр", "установ", "настро", "сервер", "сайт", "монтир", "шейдер"},
    "@учёба": {"урок", "физик", "математ", "алгебр", "геометр", "русск", "экзамен", "задач", "формул", "теорем", "стихотворен", "лабораторн"},
    "@улица": {"куп", "магазин", "аптек", "сход", "забра", "отнес", "встрет", "поездк"},
    "@связь": {"позвон", "напис", "отправ", "спрос", "узна", "договор", "сообщ"}
}

# Ассоциации близких тем для точного попадания в папки
DOMAIN_SYNONYMS = {
    "алгебр": ["математ"], "геометр": ["математ"], "интеграл": ["математ"],
    "стихотворен": ["литератур", "школьн"], "пушкин": ["литератур", "школьн"], "некрасов": ["литератур", "школьн"],
    "шейдер": ["геймдизайн", "игр"], "текстур": ["геймдизайн", "игр"], "карт": ["геймдизайн", "игр"],
    "трек": ["музык"], "басов": ["музык"], "ударн": ["музык"]
}

def russian_stemmer(word):
    w = word.lower().strip(".,!?;:\"'()[]{}—-")
    if len(w) <= 3: return w
    endings = [
        "оваться", "еваться", "иваться", "ываться", "аться", "яться", "иться", "еться",
        "уйте", "айте", "ите", "йтесь", "вшись", "вши", "щий", "щая", "щее", "щие",
        "ного", "ному", "ными", "ыми", "ими", "ать", "ять", "ить", "еть", "уть", "оть", "ыть", "ти", "чь",
        "ал", "ала", "ало", "али", "ил", "ила", "ило", "или", "ел", "ела", "ело", "ели",
        "ую", "юю", "ая", "яя", "ое", "ее", "ые", "ие", "ого", "его", "ому", "ему",
        "ов", "ев", "ей", "ам", "ям", "ах", "ях", "ом", "ем", "ой", "ей", "ии", "ия", "ие",
        "а", "я", "о", "е", "у", "ю", "ы", "и", "ь"
    ]
    for end in sorted(endings, key=len, reverse=True):
        if w.endswith(end) and len(w) - len(end) >= 3:
            return w[:-len(end)]
    return w

def normalize_raw_text(raw_text):
    text = re.sub(r'\b([А-ЯЁ])\.\s*([А-ЯЁ])\.\s*([А-ЯЁ][а-яё]+)', r'\1_\2_\3', raw_text)
    text = re.sub(r'\b([А-ЯЁ])\.\s*([А-ЯЁ][а-яё]+)', r'\1_\2', text)
    for abbr in ["т.д.", "т.п.", "стр.", "рис.", "гл.", "см.", "др.", "пр."]:
        text = text.replace(abbr, abbr.replace(".", "_"))

    raw_lines = [l.strip() for l in text.split("\n") if l.strip()]
    merged_lines = []
    for line in raw_lines:
        if not merged_lines:
            merged_lines.append(line)
        else:
            prev = merged_lines[-1]
            if prev[-1] not in ".!?;:" or line[0].islower() or line[0] in "(«\"":
                merged_lines[-1] = prev + " " + line
            else:
                merged_lines.append(line)
    return "\n".join(merged_lines)

def segment_human_speech(raw_text):
    print("  [1/5] 🔍 Пунктуационная, структурная и тематическая сегментация...")
    time.sleep(0.15)
    
    # 1. САМЫМ ПЕРВЫМ ДЕЛОМ проверяем нумерованные списки ДО склейки строк!
    raw_lines = [l.strip() for l in raw_text.split("\n") if l.strip()]
    numbered_lines = [l for l in raw_lines if re.match(r'^(?:\d+[\.\)\:]|[-*•])\s*', l)]
    if len(raw_lines) >= 3 and len(numbered_lines) >= len(raw_lines) * 0.6:
        checklist_body = [f"- [ ] {re.sub(r'^(?:\\d+[\\.\\)\\:]|[-*•])\\s*', '', l).strip()}" for l in raw_lines]
        return ["INSTRUCTION_BLOCK::" + "\n".join(checklist_body)]

    clean_text = normalize_raw_text(raw_text)
    rough_chunks = re.split(r'(?<=[.!?;])\s+|\n+', clean_text)
    clauses = []
    for chunk in rough_chunks:
        chunk = chunk.replace("_", ".").strip()
        if not chunk: continue
        # Делим также по союзам новой задачи ("а в воскресенье...", "а также...", "кстати")
        sub_parts = re.split(r',\s*(?=(?:но|однако|зато|кстати|а\s+ещё|а\s+еще|кроме\s+того|помимо\s+этого|а\s+в\s+|а\s+также)\b)', chunk, flags=re.IGNORECASE)
        for sp in sub_parts:
            cleaned = sp.strip(" ,.-—")
            if len(cleaned) >= 4:
                clauses.append(cleaned)

    # 2. Склеиваем только те 2-3 предложения, которые являются единым учебным заданием (без смены темы)
    if 2 <= len(clauses) <= 3 and len(raw_text) <= 450:
        first_stems = [russian_stemmer(w) for w in re.findall(r'[а-яёa-z0-9-]+', clauses[0].lower())]
        second_low = clauses[1].lower()
        has_topic_shift = any(second_low.startswith(m) for m in ["а вот", "и ещё", "и еще", "также", "кроме", "помимо", "кстати", "потом"])
        if any(st in ACTION_STEMS for st in first_stems) and not has_topic_shift:
            return ["COHESIVE_TASK::" + " ".join(clauses)]

    return clauses

def strip_negated_prefix(clause):
    """Если фраза начинается с отрицания, а после союза 'лучше/но' идёт реальная цель — отрезает мусор."""
    contrast_split = re.split(r'(?:,\s*|\s+)(?:лучше|вместо\s+этого|зато|но|а\s+вот)\b', clause, maxsplit=1, flags=re.IGNORECASE)
    if len(contrast_split) == 2:
        first_low = contrast_split[0].lower()
        if any(neg in first_low.split() for neg in NEGATION_TOKENS):
            return contrast_split[1].strip()
    return clause

def analyze_clause_modality(clause):
    clean_for_neg = clause.lower()
    for pattern in FALSE_NEGATION_PHRASES:
        clean_for_neg = re.sub(pattern, " ", clean_for_neg)

    tokens = re.findall(r'[а-яёa-z0-9-]+', clean_for_neg)
    stems = [russian_stemmer(t) for t in tokens]
    
    has_negation = False
    has_subjunctive = False
    negated_targets = set()

    for i, tok in enumerate(tokens):
        if tok in NEGATION_TOKENS:
            has_negation = True
            for offset in range(1, 4):
                if i + offset < len(stems):
                    negated_targets.add(stems[i + offset])
        if tok in SUBJUNCTIVE_MARKERS:
            has_subjunctive = True

    return tokens, stems, has_negation, has_subjunctive, negated_targets

def extract_temporal_and_effort(clause):
    """Вытаскивает из естественной речи относительные даты ('послезавтра', 'в пятницу') и минуты."""
    now = datetime.now()
    low = clause.lower()
    deadline_str = None
    est_minutes = 30

    # 1. Поиск явной даты ДД.ММ(.ГГ)
    m_date = re.search(r'\b(\d{1,2})\.(\d{1,2})(?:\.(\d{2,4}))?\b', low)
    if m_date:
        d, m, y = int(m_date.group(1)), int(m_date.group(2)), m_date.group(3)
        year = now.year if not y else (2000 + int(y) if len(y) == 2 else int(y))
        try:
            dt = datetime(year, m, d, 23, 59)
            deadline_str = dt.strftime("%H.%M %d.%m.%Y")
        except ValueError:
            pass

    # 2. Поиск относительных слов времени
    if not deadline_str:
        if "послезавтра" in low:
            deadline_str = (now + timedelta(days=2)).replace(hour=23, minute=59).strftime("%H.%M %d.%m.%Y")
        elif "завтра" in low:
            deadline_str = (now + timedelta(days=1)).replace(hour=23, minute=59).strftime("%H.%M %d.%m.%Y")
        elif "сегодня" in low or "вечером" in low:
            deadline_str = now.replace(hour=23, minute=59).strftime("%H.%M %d.%m.%Y")
        elif "через неделю" in low or "в следующую" in low:
            deadline_str = (now + timedelta(days=7)).replace(hour=23, minute=59).strftime("%H.%M %d.%m.%Y")
        else:
            weekdays = {"понедельник": 0, "вторник": 1, "среду": 2, "четверг": 3, "пятницу": 4, "субботу": 5, "воскресенье": 6}
            for w_name, w_idx in weekdays.items():
                if w_name in low:
                    days_ahead = (w_idx - now.weekday() + 7) % 7
                    if days_ahead == 0: days_ahead = 7
                    deadline_str = (now + timedelta(days=days_ahead)).replace(hour=23, minute=59).strftime("%H.%M %d.%m.%Y")
                    break

    # 3. Оценка трудозатрат ("на 2 часа", "минут 40", "полчаса")
    if "полчаса" in low:
        est_minutes = 30
    else:
        m_hours = re.search(r'(\d+)\s*(?:час|ч\b)', low)
        m_mins = re.search(r'(\d+)\s*(?:минут|мин\b)', low)
        if m_hours: est_minutes = int(m_hours.group(1)) * 60
        elif m_mins: est_minutes = int(m_mins.group(1))

    return deadline_str, est_minutes

def detect_tags_and_priority(tokens, stems):
    """Определяет эмоциональный приоритет и вешает контекстные @теги и #хэштеги."""
    priority = 5
    tags = set()

    for tok, st in zip(tokens, stems):
        if tok in URGENCY_WEIGHTS:
            priority += URGENCY_WEIGHTS[tok]
        for ctx_tag, trigger_stems in CONTEXT_TAGS_MAP.items():
            if st in trigger_stems:
                tags.add(ctx_tag)

    # Извлекаем явные #теги, если пользователь написал их сам
    for tok in tokens:
        if tok.startswith("#") and len(tok) > 1:
            tags.add(tok)

    return max(1, min(50, priority)), sorted(list(tags))

def classify_intent(clause, tokens, stems, has_negation, has_subjunctive, negated_targets):
    """Определяет: это Задача, Заметка или Отброшенный шум (действие всегда важнее двоеточия)."""
    if has_subjunctive and not any(t in OBLIGATION_VERBS for t in tokens):
        return "IGNORE", "Сослагательное наклонение / фантазия"

    valid_actions = [st for st in stems if st in ACTION_STEMS and st not in negated_targets]
    has_obligation = any(t in OBLIGATION_VERBS for t in tokens)
    has_knowledge = any(st in KNOWLEDGE_MARKERS for st in stems)

    if has_negation and not valid_actions and not has_obligation:
        return "IGNORE", "Отрицание действия (цель не поставлена)"

    # ГЛАВНОЕ ИСПРАВЛЕНИЕ: если есть глагол действия ("ответьте", "приведите"), это ЗАДАЧА, даже если есть двоеточие!
    if valid_actions or has_obligation:
        return "TASK", f"Цель действия (основы: {', '.join(valid_actions) if valid_actions else 'долженствование'})"

    if (":" in clause or has_knowledge):
        return "NOTE", "Информационный блок / определение / конспект"

    if len(tokens) >= 4:
        return "NOTE", "Повествовательная мысль для базы знаний"

    return "IGNORE", "Слишком короткий или бессмысленный фрагмент"

def build_folder_semantic_profiles(node, current_path=None, profiles=None):
    """Сканирует всё дерево папок и строит для каждой папки частотный вектор смыслов (TF)."""
    if current_path is None: current_path = []
    if profiles is None: profiles = []

    content = node.get("__content__", {})
    local_stems = []

    for name, item in content.items():
        # Добавляем слова из названия самого объекта (с повышенным весом x3)
        name_stems = [russian_stemmer(w) for w in re.findall(r'[а-яёa-z0-9]+', name.lower())]
        local_stems.extend(name_stems * 3)

        if item.get("__type__") == "task":
            desc_stems = [russian_stemmer(w) for w in re.findall(r'[а-яёa-z0-9]+', item.get("description", "").lower())]
            local_stems.extend(desc_stems)
        elif item.get("__type__") == "note" and not item.get("encrypted"):
            note_stems = [russian_stemmer(w) for w in re.findall(r'[а-яёa-z0-9]+', item.get("text", "")[:300].lower())]
            local_stems.extend(note_stems)
        elif item.get("__type__") == "folder":
            build_folder_semantic_profiles(item, current_path + [name], profiles)

    if current_path:
        freq_map = {}
        for st in local_stems:
            if len(st) >= 3:
                freq_map[st] = freq_map.get(st, 0) + 1
        profiles.append({
            "path": current_path,
            "node": node,
            "vector": freq_map,
            "total_words": max(1, len(local_stems))
        })
    return profiles

def levenshtein_distance(s1, s2):
    """Вычисляет редакционное расстояние между двумя словами для нечёткого поиска."""
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)
    if len(s2) == 0:
        return len(s1)
    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row
    return previous_row[-1]

def route_to_best_folder(stems, data_tree, intent_type):
    """Вычисляет TF-IDF и косинусное сходство смыслов, выбирая идеальную папку в дереве."""
    profiles = build_folder_semantic_profiles(data_tree)
    if not profiles:
        return data_tree, ["Главное меню"], 0.0

    # Считаем IDF (обратную частоту документа) по всем папкам
    total_docs = len(profiles)
    doc_freq = {}
    for prof in profiles:
        for st in prof["vector"]:
            doc_freq[st] = doc_freq.get(st, 0) + 1

    query_stems = [st for st in stems if len(st) >= 3]
    expanded_stems = list(query_stems)
    for st in query_stems:
        if st in DOMAIN_SYNONYMS:
            expanded_stems.extend(DOMAIN_SYNONYMS[st])
    query_stems = expanded_stems
    if not query_stems:
        default_name = "заметки" if intent_type == "NOTE" else "дела"
        target = data_tree.get("__content__", {}).get(default_name, data_tree)
        return target, [default_name], 0.0

    best_score = -1.0
    best_profile = None

    for prof in profiles:
        dot_product = 0.0
        norm_q = 0.0
        norm_d = 0.0

        for q_st in query_stems:
            idf = math.log((total_docs + 1) / (doc_freq.get(q_st, 0) + 1)) + 1.0
            q_weight = idf
            norm_q += q_weight ** 2

            # Прямое совпадение или нечёткое через Левенштейна (допуск 1 опечатка)
            d_tf = prof["vector"].get(q_st, 0)
            if d_tf == 0 and len(q_st) >= 5:
                for d_st, cnt in prof["vector"].items():
                    if abs(len(d_st) - len(q_st)) <= 1 and levenshtein_distance(q_st, d_st) == 1:
                        d_tf = cnt * 0.7
                        break

            if d_tf > 0:
                d_weight = (d_tf / prof["total_words"]) * idf
                dot_product += q_weight * d_weight

        for d_st, cnt in prof["vector"].items():
            idf = math.log((total_docs + 1) / (doc_freq.get(d_st, 0) + 1)) + 1.0
            norm_d += ((cnt / prof["total_words"]) * idf) ** 2

        denom = (math.sqrt(norm_q) * math.sqrt(norm_d))
        cosine_sim = (dot_product / denom) if denom > 0 else 0.0

        # Бонус, если папка соответствует типу (заметки vs дела)
        path_low = " ".join(prof["path"]).lower()
        if intent_type == "NOTE" and ("заметк" in path_low or "notes" in path_low):
            cosine_sim += 0.15
        elif intent_type == "TASK" and ("дел" in path_low or "tasks" in path_low):
            cosine_sim += 0.10

        if cosine_sim > best_score:
            best_score = cosine_sim
            best_profile = prof

    # Повышаем порог уверенности до 0.22, чтобы случайные папки не забирали чужие тексты
    if best_profile and best_score >= 0.22:
        return best_profile["node"], best_profile["path"], round(best_score, 3)

    fallback = "заметки" if intent_type == "NOTE" else "дела"
    f_node = data_tree.get("__content__", {}).get(fallback, data_tree)
    return f_node, [fallback], 0.0

STOP_WORDS_TITLE = {
    "надо", "нужно", "необходимо", "следует", "потом", "завтра", "сегодня", "послезавтра",
    "срочно", "важно", "еще", "ещё", "кстати", "очень", "просто", "короче", "мне", "меня",
    "чтобы", "как", "для", "про", "это", "все", "всё", "буду", "будем", "хочу", "пора",
    "помимо", "этого", "также", "кроме", "того", "как-нибудь", "не", "спеша", "а", "вот", "и"
}

PRONOUN_ANAPHORA = {"его", "её", "ее", "их", "нему", "ней", "ним", "ней", "них"}

def resolve_anaphora(clause, last_subject_phrase):
    if not last_subject_phrase: return clause, False
    # Игнорируем вводные обороты ("Помимо этого", "Кроме того")
    if re.match(r'^(?:помимо\s+этого|кроме\s+того|вместе\s+с\s+тем)', clause.lower()):
        return clause, False
    tokens = re.findall(r'[а-яёa-z0-9-]+', clause.lower())
    if any(tok in PRONOUN_ANAPHORA for tok in tokens):
        return f"{clause} (контекст: {last_subject_phrase})", True
    return clause, False

def generate_clean_title(clause, intent_type):
    working_text = strip_negated_prefix(clause)
    # Если это заметка с двоеточием ("Формула энергии: E = mv^2"), в заголовок берём только часть ДО двоеточия!
    if intent_type == "NOTE" and ":" in working_text:
        before_colon = working_text.split(":", 1)[0].strip()
        if len(before_colon.split()) >= 2:
            working_text = before_colon

    cleaned = re.sub(r'\b\d{1,2}\.\d{1,2}(?:\.\d{2,4})?\b', '', working_text)
    cleaned = re.sub(r'\b(?:на|за)\s+\d+\s*(?:час|часа|часов|минут|минуты|мин)\b', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\b(?:до|в|во)\s+(?:понедельник|вторник|среду|четверг|пятницу|субботу|воскресенье|завтра|послезавтра|сегодня)\b', '', cleaned, flags=re.IGNORECASE)
    
    words = [w.strip(".,!?;:\"'()") for w in cleaned.split()]
    meaningful = [w for w in words if w.lower() not in STOP_WORDS_TITLE and w.lower() not in NEGATION_TOKENS and len(w) > 1]
    if not meaningful: meaningful = words[:4]

    if intent_type == "TASK":
        action_start_idx = next((idx for idx, w in enumerate(meaningful) if russian_stemmer(w) in ACTION_STEMS), -1)
        if action_start_idx != -1:
            meaningful = meaningful[action_start_idx:]

    raw_title = " ".join(meaningful[:5]).strip()
    if not raw_title: raw_title = "Новая запись" if intent_type == "NOTE" else "Новая задача"
    return raw_title[0].upper() + raw_title[1:]

def extract_subject_phrase(tokens, stems):
    """Запоминает главный объект текущего предложения для передачи в следующее."""
    nouns = []
    for tok, st in zip(tokens, stems):
        if len(tok) >= 4 and st not in ACTION_STEMS and tok not in STOP_WORDS_TITLE and tok not in NEGATION_TOKENS:
            nouns.append(tok)
    return " ".join(nouns[:3]) if nouns else ""

def process_natural_language(raw_text, data_tree, stats):
    """Многоступенчатый когнитивный конвейер разбора живой речи с авто-связыванием и маршрутизацией."""
    print("\n" + "🧠" + "="*20 + " СЕМАНТИЧЕСКИЙ NLP-АНАЛИЗАТОР " + "="*20)
    start_time = time.time()
    
    clauses = segment_human_speech(raw_text)
    print(f"  [2/5] 🧩 Выделено смысловых сегментов (клауз): {len(clauses)}")
    time.sleep(0.2)

    last_subject = ""
    created_items = []
    last_created_note = None
    last_created_task = None

    print("  [3/5] 🔬 Морфологический анализ, фильтр отрицаний и извлечение целей...")
    for idx, raw_clause in enumerate(clauses, 1):
                # Перехват единого связного задания (например, вопрос из учебника + уточнения)
        if raw_clause.startswith("COHESIVE_TASK::"):
            full_task_text = raw_clause.replace("COHESIVE_TASK::", "", 1).strip()
            first_sentence = re.split(r'[.!?]', full_task_text)[0]
            all_tokens = re.findall(r'[а-яёa-z0-9-]+', full_task_text.lower())
            all_stems = [russian_stemmer(t) for t in all_tokens]
            dl_str, est_mins = extract_temporal_and_effort(full_task_text)
            priority, tags = detect_tags_and_priority(all_tokens, all_stems)
            title = generate_clean_title(first_sentence, "TASK")
            target_folder_node, folder_path, sim_score = route_to_best_folder(all_stems, data_tree, "TASK")
            
            folder_content = target_folder_node.setdefault("__content__", {})
            final_title = title
            cnt = 1
            while final_title in folder_content:
                final_title = f"{title}_{cnt}"; cnt += 1
                
            tags_str = f" {' '.join(tags)}" if tags else ""
            desc_final = f"{full_task_text}{tags_str}".strip()
            folder_content[final_title] = {
                "__type__": "task", "importance": priority, "base_importance": priority,
                "description": desc_final, "deadline": dl_str, "importance_boost_rate": 3 if dl_str else 0,
                "status": "создано", "est_minutes": est_mins, "created_at": time.time(),
                "raw_command": f'\\создать задачу "{final_title}" {priority} "{desc_final}"',
                "command_history": [f'\\создать задачу "{final_title}" {priority} "{desc_final}"']
            }
            stats["tasks_created"] += 1; stats["files_created"] += 1
            created_items.append(("ЗАДАЧА (Цельное задание)", final_title, " ➔ ".join(folder_path), f"Приоритет: {priority}, Сходство: {sim_score}"))
            continue
        # Перехват единой пошаговой инструкции / чек-листа
        if raw_clause.startswith("INSTRUCTION_BLOCK::"):
            body_text = raw_clause.replace("INSTRUCTION_BLOCK::", "", 1)
            first_step = body_text.split("\n")[0].replace("- [ ] ", "")
            all_tokens = re.findall(r'[а-яёa-z0-9-]+', body_text.lower())
            all_stems = [russian_stemmer(t) for t in all_tokens]
            _, tags = detect_tags_and_priority(all_tokens, all_stems)
            title = f"Инструкция: {generate_clean_title(first_step, 'NOTE')}"
            target_folder_node, folder_path, sim_score = route_to_best_folder(all_stems, data_tree, "NOTE")
            
            folder_content = target_folder_node.setdefault("__content__", {})
            final_title = title
            cnt = 1
            while final_title in folder_content:
                final_title = f"{title}_{cnt}"; cnt += 1
                
            folder_content[final_title] = {
                "__type__": "note", "text": body_text, "created_at": time.time(),
                "command_history": [f'\\написать "{final_title}" "{body_text}"']
            }
            stats["notes_created"] += 1; stats["checks_created"] += len(body_text.split("\n")); stats["files_created"] += 1
            created_items.append(("ИНСТРУКЦИЯ (Чек-лист)", final_title, " ➔ ".join(folder_path), f"Шагов: {len(body_text.split(chr(10)))}, Сходство: {sim_score}"))
            continue
        time.sleep(0.15)
        clause, was_enriched = resolve_anaphora(raw_clause, last_subject)
        positive_clause = strip_negated_prefix(clause)
        tokens, stems, has_neg, has_subj, neg_targets = analyze_clause_modality(positive_clause)
        intent, reason = classify_intent(positive_clause, tokens, stems, has_neg, has_subj, neg_targets)

        print(f"\n   ── Сегмент #{idx}: «{raw_clause}»")
        if was_enriched:
            print(f"      ↳ 🔗 Восстановлена связь с предыдущей темой: [{last_subject}]")
        print(f"      ↳ Вердикт: [{intent}] ({reason})")

        if intent == "IGNORE":
            continue

        subj = extract_subject_phrase(tokens, stems)
        if subj:
            last_subject = subj

        dl_str, est_mins = extract_temporal_and_effort(clause)
        priority, tags = detect_tags_and_priority(tokens, stems)
        title = generate_clean_title(raw_clause, intent)
        target_folder_node, folder_path, sim_score = route_to_best_folder(stems, data_tree, intent)

        # Обеспечиваем уникальность имени в целевой папке
        folder_content = target_folder_node.setdefault("__content__", {})
        final_title = title
        counter = 1
        while final_title in folder_content:
            final_title = f"{title}_{counter}"
            counter += 1

        tags_str = f" {' '.join(tags)}" if tags else ""
        full_desc = f"{clause}{tags_str}".strip()

        if intent == "TASK":
            task_obj = {
                "__type__": "task",
                "importance": priority,
                "base_importance": priority,
                "description": full_desc,
                "deadline": dl_str,
                "importance_boost_rate": 3 if dl_str else 0,
                "status": "создано",
                "est_minutes": est_mins,
                "created_at": time.time(),
                "raw_command": f'\\создать задачу "{final_title}" {priority} "{full_desc}"'
            }
            if last_created_note and last_created_note["folder"] == " ➔ ".join(folder_path):
                task_obj["linked_note"] = last_created_note["name"]
                print(f"      ↳ 📎 Авто-связка с заметкой: [{last_created_note['name']}]")

            folder_content[final_title] = task_obj
            stats["tasks_created"] += 1
            stats["files_created"] += 1
            last_created_task = {"name": final_title, "obj": task_obj, "folder": " ➔ ".join(folder_path)}
            created_items.append(("ЗАДАЧА", final_title, " ➔ ".join(folder_path), f"Приоритет: {priority}, Сходство: {sim_score}"))

        elif intent == "NOTE":
            note_obj = {
                "__type__": "note",
                "text": full_desc,
                "created_at": time.time(),
                "raw_command": f'\\написать "{final_title}" "{full_desc}"'
            }
            folder_content[final_title] = note_obj
            stats["notes_created"] += 1
            stats["files_created"] += 1
            last_created_note = {"name": final_title, "folder": " ➔ ".join(folder_path)}
            if last_created_task and last_created_task["folder"] == " ➔ ".join(folder_path):
                last_created_task["obj"]["linked_note"] = final_title
                print(f"      ↳ 📎 Привязана к задаче: [{last_created_task['name']}]")
            created_items.append(("ЗАМЕТКА", final_title, " ➔ ".join(folder_path), f"Теги: {tags_str if tags_str else 'нет'}, Сходство: {sim_score}"))

    elapsed = round(time.time() - start_time, 2)
    print("\n  [5/5] ✅ Сводка когнитивной маршрутизации:")
    print("-" * 70)
    if not created_items:
        print("  ⚠️ Полезных целей или заметок в тексте не обнаружено (всё отсеяно фильтрами).")
    else:
        for kind, name, path, meta in created_items:
            print(f"  • [{kind}] «{name}» ➔ Папка: [{path}] ({meta})")
    print(f"\n⏱️ Анализ завершён за {elapsed} сек.")
    print("="*70)

def launch_workspace_context(task_obj):
    """Открывает привязанные к задаче файлы и окружение (на ПК запускает окна, на телефоне выводит памятку)."""
    attached = task_obj.get("attached_file")
    linked_note = task_obj.get("linked_note")
    desc = task_obj.get("description", "")

    print("\n🚀 СБОРЩИК РАБОЧЕГО ПРОСТРАНСТВА:")
    print("="*50)
    if linked_note:
        print(f"  📝 Привязанный конспект в базе: [{linked_note}]")
    
    # Ищем веб-ссылки внутри описания задачи
    urls = re.findall(r'https?://[^\s]+', desc)
    for u in urls:
        print(f"  🌐 Найдена ссылка в описании: {u}")
        if os.name == "nt":
            try:
                os.startfile(u)
            except Exception:
                pass

    if attached:
        print(f"  📎 Локальный файл: {attached}")
        if os.name == "nt":
            if os.path.exists(attached):
                try:
                    os.startfile(attached)
                    print("  ✅ Файл успешно запущен в среде Windows!")
                except Exception as e:
                    print(f"  ❌ Ошибка запуска файла: {e}")
            else:
                print("  ⚠️ Файл не найден по указанному пути на диске.")
        else:
            # Безопасный режим для Android / Termux
            print("  📱 [Мобильный режим]: Автозапуск окон Windows отключён, путь сохранён как памятка.")
    print("="*50)

if __name__ == "__main__":
    # Автономный стенд для тестирования NLP-движка
    sample_tree = {
        "__type__": "folder",
        "__content__": {
            "дела": {"__type__": "folder", "__content__": {
                "физика": {"__type__": "folder", "__content__": {"задачи по механике": {"__type__": "task", "description": "законы ньютона"}}},
                "геймдизайн": {"__type__": "folder", "__content__": {"прототип игры": {"__type__": "task", "description": "написать код шейдеров"}}}
            }},
            "заметки": {"__type__": "folder", "__content__": {}}
        }
    }
    sample_stats = {"tasks_created": 0, "notes_created": 0, "files_created": 0}
    test_speech = (
        "Я сегодня точно не буду есть яблоки и смотреть сериалы, лучше срочно решить задачи по законам Ньютона до пятницы на 2 часа. "
        "Кстати, формула второго закона Ньютона: F = m * a. "
        "А ещё надо протестировать новый шейдер воды в прототипе игры завтра вечером!"
    )
    process_natural_language(test_speech, sample_tree, sample_stats)