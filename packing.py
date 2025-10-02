import math
import os
from collections import defaultdict
from rectpack import newPacker, MaxRectsBssf
from utils import generate_dxf_filename
from config import logger
from dxf_generator import (
    create_new_dxf,
    add_sheet_outline,
    add_detail_to_sheet,
    add_layout_filename_title,
    add_details_list
)
from remnants_new import NewRemnantsManager
from constants import (
    MATERIALS_REQUIRED_COLUMNS,
    DETAILS_REQUIRED_COLUMNS,
    DEFAULT_MARGIN,
    DEFAULT_KERF
)
import numpy as np


def hybrid_sort(rectangles):
    """Сортировка деталей для HybridMaxRects - сначала большие, потом средние, потом мелкие."""
    large, medium, small = [], [], []
    for w, h, idx in rectangles:
        if w > 2000:
            large.append((w, h, idx))
        elif w < 800:
            small.append((w, h, idx))
        else:
            medium.append((w, h, idx))
    return (sorted(large, key=lambda x: -(x[0] * x[1])) +
            sorted(medium, key=lambda x: -(x[0] * x[1])) +
            sorted(small, key=lambda x: (-x[0], -x[1])))


def format_remnant_id(remnant_id):
    """
    Форматирует ID остатка для отображения в имени файла.
    Убирает десятичную точку и нули у числовых ID.

    Args:
        remnant_id: ID остатка из таблицы

    Returns:
        Форматированный ID остатка для имени файла
    """
    # Проверка на None
    if remnant_id is None:
        return "unknown"

    # Преобразуем в строку, если ещё не строка
    if not isinstance(remnant_id, str):
        # Если это число с десятичной точкой (например 14.0)
        if isinstance(remnant_id, float) and remnant_id.is_integer():
            # Преобразуем в целое число и затем в строку (14.0 -> 14)
            return str(int(remnant_id))
        return str(remnant_id)

    # Для строковых значений, пробуем преобразовать к целому числу, если это число с точкой
    try:
        if '.' in remnant_id:
            float_val = float(remnant_id)
            if float_val.is_integer():
                return str(int(float_val))
    except (ValueError, TypeError):
        pass

    return remnant_id


import pandas as pd


def make_json_serializable(value):
    """Recursively convert numpy/pandas values to JSON-serializable primitives."""
    if isinstance(value, dict):
        return {str(k): make_json_serializable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [make_json_serializable(item) for item in value]
    if isinstance(value, tuple):
        return [make_json_serializable(item) for item in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        num = float(value)
        if math.isnan(num) or math.isinf(num):
            return None
        return num
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if value is pd.NA:
        return None
    if isinstance(value, (pd.Timestamp, pd.Timedelta)):
        return value.isoformat()
    if isinstance(value, (pd.Series, pd.Index)):
        return make_json_serializable(value.tolist())
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    return value


def safe_get(part_data, key, default=None):
    """Безпечно отримує значення, перевіряючи на pd.isna."""
    val = part_data.get(key, default)
    if pd.isna(val):
        return default
    return val


DXF_OUTPUT_DIR = "dxf_output"


def _generate_dxfs_from_layout(layout_data, margin, kerf):
    """Створює DXF файли на основі вже згенерованого розкладу."""
    if not layout_data or not layout_data.get('sheets'):
        logger.info("DXF генерація пропущена: відсутні листи у розкладі.")
        return

    try:
        os.makedirs(DXF_OUTPUT_DIR, exist_ok=True)
    except OSError as exc:
        logger.error(f"Не вдалося створити директорію для DXF: {exc}")
        return

    for sheet in layout_data['sheets']:
        try:
            sheet_length = float(sheet['dimensions']['width'])
            sheet_width = float(sheet['dimensions']['height'])

            doc, msp = create_new_dxf()
            add_sheet_outline(msp, sheet_length, sheet_width, margin)

            details_list = []
            for part in sheet.get('parts', []):
                base_part_id = str(part['id']).split('-')[0]
                detail_info = {
                    'part_id': base_part_id,
                    'order_id': part.get('order_id'),
                    'length_mm': float(part['dimensions']['width']),
                    'width_mm': float(part['dimensions']['height']),
                    'material': part.get('material', 'S'),
                    'bevel_type': part.get('bevel_type', ''),
                    'bevel_offset_mm': part.get('bevel_offset_mm', 0.0),
                    'f_long': part.get('f_long', 0),
                    'f_short': part.get('f_short', 0),
                    'thickness_mm': part.get('thickness_mm'),
                }

                rect_width = float(part['dimensions']['width'])
                rect_height = float(part['dimensions']['height'])
                if part.get('is_rotated'):
                    rect_width, rect_height = rect_height, rect_width

                rect_info = {
                    'x': float(part['position']['x']) + margin,
                    'y': float(part['position']['y']) + margin,
                    'width': rect_width,
                    'height': rect_height,
                    'rotated': bool(part.get('is_rotated'))
                }

                detail_tuple = add_detail_to_sheet(msp, detail_info, rect_info, kerf)
                if detail_tuple:
                    details_list.append(detail_tuple)

            filename = sheet.get('filename') or generate_dxf_filename(sheet)
            add_layout_filename_title(msp, sheet_length, sheet_width, filename)
            add_details_list(msp, sheet_width, details_list, filename=filename)

            output_path = os.path.join(DXF_OUTPUT_DIR, filename)
            doc.saveas(output_path)
            logger.info(f"Збережено DXF: {output_path}")
        except Exception as exc:
            logger.error(f"Помилка під час створення DXF для листа {sheet.get('id')}: {exc}")


def pack_details_for_api(details_df, materials_df, settings):
    """
    Обгортка для процесу розкрою, яка повертає результат у форматі JSON для API.

    Args:
        details_df (pd.DataFrame): DataFrame з деталями.
        materials_df (pd.DataFrame): DataFrame з матеріалами.
        settings (dict): Налаштування з фронтенду (margin, kerf).

    Returns:
        dict: Словник з розкладеними та нерозкладеними деталями.
    """
    margin = settings.get('margin', DEFAULT_MARGIN)
    kerf = settings.get('kerf', DEFAULT_KERF)

    logger.info("Запуск API-орієнтованого процесу розкрою...")
    logger.debug(f"Налаштування: margin={margin}, kerf={kerf}")

    # Списки для зберігання результатів
    placed_sheets_data = []
    all_packed_part_indices = set()
    layout_sheet_counter = 1

    remnants_manager = NewRemnantsManager(margin=margin)
    sheets_registry = {}
    sheet_registry_counter = 0
    used_sheets_counter = defaultdict(int)
    used_remnant_ids_global = set()
    output_dir = os.getcwd()

    # Копії для безпечної модифікації
    current_materials_df = materials_df.copy()
    all_details_df = details_df.copy()
    all_details_df['original_index'] = all_details_df.index

    logger.debug(f"Початкові деталі (перші 5):\n{all_details_df.head().to_string()}")
    unique_combinations = all_details_df[['thickness_mm', 'material']].drop_duplicates()

    for _, row in unique_combinations.iterrows():
        thickness = row['thickness_mm']
        material = row['material']
        logger.info(f"\nОбробка: товщина={thickness}, матеріал={material}")

        logger.debug(f"Фільтрація деталей для товщини={thickness}, матеріалу={material}")
        # --- Підготовка даних для поточної групи ---
        detail_mask = (all_details_df['thickness_mm'] == thickness) & (all_details_df['material'] == material)
        material_details = all_details_df[detail_mask].copy()
        logger.debug(f"Знайдено {len(material_details)} деталей для поточної комбінації.")

        logger.debug(f"Фільтрація матеріалів для товщини={thickness}, матеріалу={material}")
        material_mask = (current_materials_df['thickness_mm'] == thickness) & (current_materials_df['material'] == material)
        material_sheets = current_materials_df[material_mask].copy()
        logger.debug(f"Знайдено {len(material_sheets)} матеріалів для поточної комбінації.")

        if material_details.empty or material_sheets.empty:
            logger.info("Немає деталей або матеріалів для цієї комбінації.")
            continue

        rects_to_pack = []
        for _, detail in material_details.iterrows():
            packing_width = detail['length_mm'] + kerf
            packing_height = detail['width_mm'] + kerf
            # Захист від нечислових значень у колонці 'quantity'
            try:
                quantity = max(1, int(detail.get('quantity', 1)))
                logger.debug(f"Деталь {detail.get('part_id', 'N/A')} (idx {detail['original_index']}): довжина={detail['length_mm']}, ширина={detail['width_mm']}, кількість={quantity}")
            except (ValueError, TypeError):
                logger.warning(f"Некоректне значення кількості для деталі {detail.get('part_id', 'N/A')}: '{detail.get('quantity', 1)}'. Використовується 1.")
                quantity = 1
            for _ in range(quantity):
                # Використовуємо 'original_index' як унікальний ID для rectpack
                rects_to_pack.append((packing_width, packing_height, detail['original_index']))
        logger.debug(f"Підготовлено {len(rects_to_pack)} прямокутників для пакування.")

        # --- Підготовка контейнерів (залишки та листи) ---
        remnants = []
        remnant_sheets = material_sheets[material_sheets['is_remnant'].astype(str).str.lower() == 'true'].copy()
        logger.debug(f"Знайдено {len(remnant_sheets)} рядків залишків.")

        for _, r_row in remnant_sheets.iterrows():
            for _ in range(int(r_row.get('total_quantity', 1))):
                raw_id = r_row.get('remnant_id')
                if raw_id is not None and pd.notna(raw_id):
                    original_id = format_remnant_id(raw_id)
                else:
                    original_id = f"remnant_{len(remnants)}"

                remnants.append({
                    'width': float(r_row['sheet_width_mm']),
                    'length': float(r_row['sheet_length_mm']),
                    'original_id': original_id,
                    'is_remnant': True
                })
        remnants.sort(key=lambda x: x['width'] * x['length'], reverse=True)
        logger.debug(f"Підготовлено {len(remnants)} об'єктів залишків.")

        full_sheets = []
        full_sheet_rows = material_sheets[material_sheets['is_remnant'].astype(str).str.lower() == 'false']
        logger.debug(f"Знайдено {len(full_sheet_rows)} рядків цілих листів.")
        for _, s_row in full_sheet_rows.iterrows():
            for i in range(int(s_row.get('total_quantity', 1))):
                full_sheets.append({
                    'width': float(s_row['sheet_width_mm']),
                    'length': float(s_row['sheet_length_mm']),
                    'original_id': f"{material}-sheet-{i+1}",
                    'is_remnant': False
                })
        logger.debug(f"Підготовлено {len(full_sheets)} об'єктів цілих листів.")

        all_containers = remnants + full_sheets
        if not all_containers:
            logger.warning("Немає контейнерів для розкрою.")
            continue

        # --- Процес розкрою ---
        packer = newPacker(rotation=True, pack_algo=MaxRectsBssf)
        logger.debug("Додавання прямокутників до пакувальника...")
        for r in rects_to_pack:
            packer.add_rect(r[0], r[1], rid=r[2])

        logger.debug("Додавання контейнерів до пакувальника...")
        for idx, container in enumerate(all_containers):
            packer.add_bin(
                container['length'] - 2 * margin,
                container['width'] - 2 * margin,
                bid=idx
            )

        logger.debug("Запуск пакування...")
        packer.pack()

        # --- Форматування результату ---
        for bin_result in packer:
            container_idx = getattr(bin_result, 'bid', None)
            if container_idx is None or container_idx >= len(all_containers):
                logger.warning("Отримано бін без коректного індексу, пропускаємо")
                continue

            container_data = all_containers[container_idx]
            rects_in_bin = list(bin_result)
            if not rects_in_bin:
                continue

            sheet_parts = []
            
            for rect in rects_in_bin:
                part_index = rect.rid
                logger.debug(f"Обробка розміщеної деталі з original_index={part_index} на контейнері {container_data.get('original_id', 'N/A')}")
                original_part_data = all_details_df.loc[part_index]

                # Зберігаємо індекс упакованої деталі
                all_packed_part_indices.add(part_index)
                logger.debug(f"Деталь {original_part_data.get('part_id', 'N/A')} розміщена на x={rect.x}, y={rect.y}, width={rect.width}, height={rect.height}")


                # Визначаємо, чи була деталь повернута
                is_rotated = (abs((original_part_data['length_mm'] + kerf) - rect.width) > 0.1)

                part_dict = {
                    "id": f"{original_part_data['part_id']}-{len(sheet_parts)}", # Створюємо унікальний ID для фронтенду
                    "order_id": str(safe_get(original_part_data, 'order_id', '')),
                    "dimensions": {
                        "width": float(original_part_data['length_mm']),
                        "height": float(original_part_data['width_mm'])
                    },
                    "material": str(original_part_data['material']),
                    "color": str(safe_get(original_part_data, 'color', 'bg-gray-400')),
                    "bevel_type": str(safe_get(original_part_data, 'bevel_type', 'none')),
                    "f_long": int(safe_get(original_part_data, 'f_long', 0)),
                    "f_short": int(safe_get(original_part_data, 'f_short', 0)),
                    "bevel_offset_mm": float(safe_get(original_part_data, 'bevel_offset_mm', 0.0)),
                    "thickness_mm": float(original_part_data['thickness_mm']),
                    "position": {"x": float(rect.x), "y": float(rect.y)},
                    "is_rotated": bool(is_rotated)
                }
                sheet_parts.append(part_dict)
            logger.debug(f"Контейнер {container_data.get('original_id', 'N/A')} має {len(sheet_parts)} розміщених деталей.")

            if sheet_parts:
                sheet_id = f"layout-sheet-{layout_sheet_counter}"
                layout_sheet_counter += 1

                sheet_data = {
                    "id": sheet_id,
                    "original_id": str(container_data['original_id']),
                    "dimensions": {
                        "width": float(container_data['length']),
                        "height": float(container_data['width'])
                    },
                    "material": str(material),
                    "is_remnant": bool(container_data['is_remnant']),
                    "parts": sheet_parts
                }
                # Генеруємо ім'я файлу тут
                sheet_data["filename"] = generate_dxf_filename(sheet_data)
                logger.debug(f"Згенероване ім'я файлу для листа {sheet_id}: {sheet_data['filename']}")
                placed_sheets_data.append(sheet_data)

                placements = [
                    (float(rect.x), float(rect.y), float(rect.width), float(rect.height), rect.rid)
                    for rect in rects_in_bin
                ]

                sheets_registry[sheet_registry_counter] = {
                    "key": (thickness, material),
                    "sheet_length": float(container_data['length']),
                    "sheet_width": float(container_data['width']),
                    "placements": placements,
                    "container_type": "remnant" if container_data['is_remnant'] else "sheet",
                    "source_remnant_id": str(container_data['original_id']) if container_data['is_remnant'] else None,
                }
                sheet_registry_counter += 1

                if container_data['is_remnant']:
                    used_remnant_ids_global.add(str(container_data['original_id']))
                else:
                    used_sheets_counter[(thickness, material)] += 1

    # --- Визначення нерозкладених деталей ---
    unplaced_parts_data = []
    all_detail_indices = set(all_details_df['original_index'])
    unplaced_indices = all_detail_indices - all_packed_part_indices

    if unplaced_indices:
        logger.debug(f"Знайдено {len(unplaced_indices)} нерозміщених деталей.")
        unplaced_df = all_details_df[all_details_df['original_index'].isin(unplaced_indices)]
        for _, part_row in unplaced_df.iterrows():
            unplaced_parts_data.append({ # Використовуємо 'part_id' з CSV
                "id": str(part_row['part_id']),
                "order_id": str(safe_get(part_row, 'order_id', '')),
                "dimensions": {
                    "width": float(part_row['length_mm']),
                    "height": float(part_row['width_mm'])
                },
                "material": str(part_row['material']),
                "color": str(safe_get(part_row, 'color', 'bg-gray-400')),
                "bevel_type": str(safe_get(part_row, 'bevel_type', 'none')),
                "f_long": int(safe_get(part_row, 'f_long', 0)),
                "f_short": int(safe_get(part_row, 'f_short', 0)),
                "bevel_offset_mm": float(safe_get(part_row, 'bevel_offset_mm', 0.0)),
                "thickness_mm": float(part_row['thickness_mm']),
            })

    logger.info(f"Розкрій завершено. Розкладено на {len(placed_sheets_data)} листів. Не розкладено: {len(unplaced_parts_data)} деталей.")

    layout_data = {
        "sheets": placed_sheets_data,
        "unplacedParts": unplaced_parts_data
    }

    if sheets_registry:
        try:
            updated_materials_df, remnant_metrics = remnants_manager.process_packing_results(
                materials_df,
                sheets_registry,
                used_sheets_counter,
                used_remnant_ids_global,
                output_dir,
            )
            if remnant_metrics.get("updated_materials_saved"):
                logger.info(
                    f"Оновлена таблиця матеріалів (API) збережена у {remnant_metrics['updated_materials_path']}")
        except Exception as exc:
            logger.error(f"Не вдалося оновити таблицю матеріалів через API: {exc}")

    # Генеруємо DXF-файли для поточного розкладу
    _generate_dxfs_from_layout(layout_data, margin, kerf)

    return make_json_serializable(layout_data)


def pack_and_generate_dxf(details_df, materials_df, margin=DEFAULT_MARGIN, kerf=DEFAULT_KERF):
    """
    Упаковывает детали и генерирует DXF файлы с приоритетом остатков.
    Гарантирует сохранение оригинальных remnant_id при создании карт раскроя.

    Args:
        details_df: DataFrame с деталями
        materials_df: DataFrame с материалами
        margin: отступ от края листа (мм)
        kerf: диаметр фрезы (мм)

    Returns:
        tuple: (словарь упаковщиков, количество использованных листов, количество карт раскроя)
    """
    # Импортируем нужные алгоритмы из rectpack
    from rectpack import MaxRectsBaf, MaxRectsBssf

    print("Запуск упаковки с полным приоритетом остатков")
    logger.info("Запуск упаковки с полным приоритетом остатков")

    packers_by_material = {}
    total_used_sheets = 0
    layout_count = 0  # Подсчёт созданных карт раскроя
    current_materials_df = materials_df.copy()

    remnants_manager = NewRemnantsManager(margin=margin)
    sheets_registry = {}
    sheet_registry_counter = 0
    used_sheets_counter = defaultdict(int)
    all_used_remnant_ids = set()
    output_dir = os.getcwd()

    # Проверка наличия обязательных колонок
    for col in MATERIALS_REQUIRED_COLUMNS:
        if col not in current_materials_df.columns:
            logger.error(f"Отсутствует колонка '{col}' в materials_df")
            raise ValueError(f"Missing column '{col}' in materials_df")
    for col in DETAILS_REQUIRED_COLUMNS:
        if col not in details_df.columns:
            logger.error(f"Отсутствует колонка '{col}' в details_df")
            raise ValueError(f"Missing column '{col}' in details_df")

    # Добавляем колонку remnant_id, если её нет в таблице материалов
    if 'remnant_id' not in current_materials_df.columns:
        current_materials_df['remnant_id'] = None
        logger.info(
            "Добавлена колонка 'remnant_id' со значением None для исходной таблицы материалов")

    unique_combinations = details_df[[
        'thickness_mm', 'material']].drop_duplicates()
    logger.info(
        f"Найдено {len(unique_combinations)} комбинаций материалов/толщин")

    for _, row in unique_combinations.iterrows():
        thickness = row['thickness_mm']
        material = row['material']
        material_key = thickness if material == 'S' else f"{thickness}_{material}"
        logger.info(
            f"\nОбработка: толщина={thickness}, материал={material}, ключ={material_key}")

        # Выбираем детали для текущей комбинации материал/толщина
        detail_mask = (details_df['thickness_mm'] == thickness) & (
            details_df['material'] == material)
        material_details = details_df[detail_mask].copy()
        if material_details.empty:
            logger.info("Нет деталей для этой комбинации")
            continue

        # Выбираем листы материала для текущей комбинации
        material_mask = (current_materials_df['thickness_mm'] == thickness) & (
            current_materials_df['material'] == material)
        material_sheets = current_materials_df[material_mask].copy()
        if material_sheets.empty:
            logger.info("Нет листов материала для этой комбинации")
            continue

        # Подготовка деталей для упаковки
        rects_to_pack = []
        material_details = material_details.reset_index(drop=True)
        for idx, detail in material_details.iterrows():
            packing_width = detail['length_mm'] + kerf
            packing_height = detail['width_mm'] + kerf
            if packing_width <= 0 or packing_height <= 0:
                logger.info(
                    f"Пропуск детали {detail['part_id']}: некорректные размеры {packing_width}x{packing_height}")
                continue
            quantity = max(1, int(detail.get('quantity', 1)))
            for _ in range(quantity):
                rects_to_pack.append((packing_width, packing_height, idx))

        if not rects_to_pack:
            logger.info("Нет деталей для упаковки")
            continue

        logger.info(f"Подготовлено {len(rects_to_pack)} деталей для упаковки")

        # Подготовка остатков
        remnants = []
        remnant_sheets = material_sheets[material_sheets['is_remnant'] == True].copy(
        )
        logger.info(f"Найдено {len(remnant_sheets)} типов остатков")

        # Создаем словарь для просмотра остатков по их ID
        remnant_by_id = {}

        # Добавляем остатки в список
        for _, row in remnant_sheets.iterrows():
            # Получаем remnant_id - ключевое значение
            remnant_id = row.get('remnant_id', None)
            if remnant_id is None:
                logger.warning(f"Пропуск остатка без ID: {row}")
                continue

            remnant_length = float(row['sheet_length_mm'])
            remnant_width = float(row['sheet_width_mm'])

            # Проверяем размеры
            if remnant_length <= 0 or remnant_width <= 0:
                logger.warning(
                    f"Пропуск остатка с ID={remnant_id} с некорректными размерами: {remnant_length}x{remnant_width}")
                continue

            # Добавляем каждый экземпляр остатка
            for _ in range(int(row['total_quantity'])):
                remnant = {
                    'width': remnant_width,
                    'length': remnant_length,
                    'remnant_id': remnant_id,
                    'width_with_margin': remnant_width - 2 * margin,
                    'length_with_margin': remnant_length - 2 * margin
                }
                remnants.append(remnant)

                # Сохраняем для быстрого доступа
                remnant_by_id[remnant_id] = remnant

            logger.info(
                f"Добавлен остаток с ID={remnant_id}, размеры={remnant_length}x{remnant_width}")

        logger.info(f"Подготовлено {len(remnants)} остатков")

        # Сортируем остатки по убыванию площади
        if remnants:
            remnants.sort(key=lambda x: x['width'] * x['length'], reverse=True)
            logger.info("Остатки отсортированы по площади (убывание)")

        # Подготовка целых листов
        full_sheets = []
        full_sheet_rows = material_sheets[material_sheets['is_remnant'] == False]

        for _, row in full_sheet_rows.iterrows():
            sheet_length = float(row['sheet_length_mm'])
            sheet_width = float(row['sheet_width_mm'])

            # Проверяем размеры
            if sheet_length <= 0 or sheet_width <= 0:
                logger.warning(
                    f"Пропуск листа с некорректными размерами: {sheet_length}x{sheet_width}")
                continue

            # Добавляем каждый экземпляр листа
            for _ in range(int(row['total_quantity'])):
                full_sheets.append({
                    'width': sheet_width,
                    'length': sheet_length,
                    'width_with_margin': sheet_width - 2 * margin,
                    'length_with_margin': sheet_length - 2 * margin
                })

        logger.info(f"Подготовлено {len(full_sheets)} целых листов")

        if not remnants and not full_sheets:
            logger.info("Нет контейнеров для упаковки")
            continue

        # Сортируем детали для более эффективной упаковки
        rects_to_pack = hybrid_sort(rects_to_pack)

        # Подготовка упаковщиков
        # Список упаковщиков (container_type, container_id, packer)
        all_packers = []
        used_remnant_ids = set()  # Набор использованных remnant_id
        used_full_sheets = 0  # Счетчик использованных целых листов

        # ФАЗА 1: Упаковка в остатки
        logger.info("\nФаза 1: Упаковка в остатки")

        for remnant in remnants:
            remnant_id = remnant['remnant_id']

            # Создаем отдельный упаковщик для каждого остатка
            logger.info(f"Создание упаковщика для остатка с ID={remnant_id}")
            packer = newPacker(rotation=True, pack_algo=MaxRectsBaf)

            # Важно: используем размеры с учетом отступов
            width_with_margin = remnant['width_with_margin']
            length_with_margin = remnant['length_with_margin']

            # Добавляем контейнер с размерами за вычетом отступов
            packer.add_bin(length_with_margin, width_with_margin)

            # Находим неупакованные детали
            remaining_rects = []
            packed_ids = set()
            for p_type, p_id, p in all_packers:
                if len(p) > 0 and p[0]:  # Проверяем наличие контейнера и деталей
                    for rect in p[0]:
                        packed_ids.add(rect.rid)

            for w, h, idx in rects_to_pack:
                if idx not in packed_ids:
                    remaining_rects.append((w, h, idx))

            # Добавляем все неупакованные детали
            for w, h, idx in remaining_rects:
                packer.add_rect(w, h, idx)

            # Выполняем упаковку
            packer.pack()

            # Проверяем, есть ли что-то в упаковщике
            # Пустой контейнер или нет контейнеров
            if len(packer) == 0 or not packer[0]:
                logger.info(
                    f"Остаток с ID={remnant_id} не использован - не удалось упаковать детали")
                continue

            # Если упаковка успешна, сохраняем результат
            logger.info(f"Остаток с ID={remnant_id} успешно использован")
            all_packers.append(("remnant", remnant_id, packer))
            used_remnant_ids.add(remnant_id)

        logger.info(f"Использовано остатков: {len(used_remnant_ids)}")

        # ФАЗА 2: Упаковка оставшихся деталей в целые листы
        logger.info("\nФаза 2: Упаковка в целые листы")

        # Находим все детали, которые уже упакованы
        packed_rects = set()
        for p_type, p_id, packer in all_packers:
            # Проверяем наличие контейнера и деталей
            if len(packer) > 0 and packer[0]:
                packed_rects.update(rect.rid for rect in packer[0])

        # Определяем неупакованные детали
        remaining_rects = [(w, h, idx)
                           for w, h, idx in rects_to_pack if idx not in packed_rects]

        if remaining_rects and full_sheets:
            logger.info(
                f"Осталось упаковать {len(remaining_rects)} деталей в целые листы")

            # Упаковываем оставшиеся детали в целые листы
            for i, sheet in enumerate(full_sheets):
                if not remaining_rects:
                    break

                # Создаем упаковщик для текущего листа
                packer = newPacker(rotation=True, pack_algo=MaxRectsBssf)

                # Добавляем контейнер с размерами за вычетом отступов
                packer.add_bin(sheet['length_with_margin'],
                               sheet['width_with_margin'])

                # Добавляем все оставшиеся детали
                for w, h, idx in remaining_rects:
                    packer.add_rect(w, h, idx)

                # Выполняем упаковку
                packer.pack()

                # Проверяем, есть ли что-то в упаковщике
                # Пустой контейнер или нет контейнеров
                if len(packer) == 0 or not packer[0]:
                    continue

                # Если упаковка успешна, сохраняем результат
                sheet_id = i  # Просто индекс листа
                all_packers.append(("sheet", sheet_id, packer))
                used_full_sheets += 1

                # Обновляем список упакованных деталей
                newly_packed = set(rect.rid for rect in packer[0])
                packed_rects.update(newly_packed)

                # Обновляем список оставшихся деталей
                remaining_rects = [
                    (w, h, idx) for w, h, idx in remaining_rects if idx not in newly_packed]

                logger.info(f"Лист {i}: упаковано {len(newly_packed)} деталей")

        logger.info(f"Использовано целых листов: {used_full_sheets}")

        # ФАЗА 3: Создание DXF файлов и финального упаковщика
        logger.info("\nФаза 3: Создание DXF файлов")

        # Создаем финальный упаковщик
        final_packer = newPacker(rotation=True, pack_algo=MaxRectsBssf)
        bin_counter = 0

        # Обрабатываем каждый упаковщик
        for container_type, container_id, packer in all_packers:
            # Пропускаем пустые контейнеры
            if len(packer) == 0 or not packer[0]:
                continue

            # Определяем тип контейнера
            is_remnant = (container_type == "remnant")
            remnant_id = container_id if is_remnant else None

            # Получаем информацию о размерах
            if is_remnant:
                # Для остатка
                remnant = remnant_by_id.get(remnant_id)
                if not remnant:
                    logger.error(
                        f"Не найдена информация об остатке с ID={remnant_id}")
                    continue

                original_width = remnant['width']
                original_length = remnant['length']
                width_with_margin = remnant['width_with_margin']
                length_with_margin = remnant['length_with_margin']
            else:
                # Для целого листа
                sheet_idx = container_id
                if sheet_idx >= len(full_sheets):
                    logger.error(
                        f"Индекс листа {sheet_idx} выходит за пределы списка листов")
                    continue

                sheet = full_sheets[sheet_idx]
                original_width = sheet['width']
                original_length = sheet['length']
                width_with_margin = sheet['width_with_margin']
                length_with_margin = sheet['length_with_margin']

            placements = [
                (float(rect.x), float(rect.y), float(rect.width), float(rect.height), rect.rid)
                for rect in packer[0]
            ]

            sheets_registry[sheet_registry_counter] = {
                "key": (thickness, material),
                "sheet_length": float(original_length),
                "sheet_width": float(original_width),
                "placements": placements,
                "container_type": container_type,
                "source_remnant_id": remnant_id,
            }
            sheet_registry_counter += 1

            # Создаем DXF документ
            try:
                doc, msp = create_new_dxf()
                add_sheet_outline(msp, original_length, original_width, margin)
                details_list = []

                # Добавляем все детали в DXF
                for rect in packer[0]:
                    idx = rect.rid
                    detail = material_details.iloc[idx]

                    # Рассчитываем фактические размеры детали (за вычетом kerf)
                    rect_width = rect.width - kerf
                    rect_height = rect.height - kerf

                    # Определяем, была ли деталь повернута
                    orig_width = detail['length_mm']
                    orig_height = detail['width_mm']
                    is_rotated = (abs(rect_width - orig_width) >
                                  0.1) or (abs(rect_height - orig_height) > 0.1)

                    # Создаем информацию о детали для DXF
                    detail_rect = {
                        'x': rect.x + margin,
                        'y': rect.y + margin,
                        'width': rect_width,
                        'height': rect_height,
                        'rotated': is_rotated
                    }

                    # Добавляем деталь в DXF
                    detail_info = add_detail_to_sheet(
                        msp, detail, detail_rect, kerf)
                    if detail_info:
                        details_list.append(detail_info)

                # Формируем имя файла
                if is_remnant:
                    # Для остатка используем original remnant_id
                    # Форматируем ID (убираем .0 в конце для целых значений)
                    formatted_id = format_remnant_id(remnant_id)

                    # Преобразуем thickness в целое число, если оно целое
                    thickness_int = int(thickness) if float(
                        thickness).is_integer() else thickness

                    # Формируем имя файла с целыми значениями размеров
                    length_int = int(original_length)
                    width_int = int(original_width)

                    if material != 'S':
                        output_file = f"{formatted_id}_{length_int}x{width_int}_{thickness_int}mm_{material}.dxf"
                    else:
                        output_file = f"{formatted_id}_{length_int}x{width_int}_{thickness_int}mm.dxf"

                    logger.info(
                        f"Создается карта раскроя для остатка с ID={remnant_id} → {formatted_id}, файл={output_file}")
                else:
                    # Для целого листа используем счетчик
                    sheet_idx = container_id

                    # Преобразуем thickness в целое число, если оно целое
                    thickness_int = int(thickness) if float(
                        thickness).is_integer() else thickness

                    if material != 'S':
                        output_file = f"sheet_{thickness_int}mm_{material}_{sheet_idx}.dxf"
                    else:
                        output_file = f"sheet_{thickness_int}mm_{sheet_idx}.dxf"
                    logger.info(
                        f"Создается карта раскроя для целого листа: {output_file}")

                # Добавляем заголовок
                add_layout_filename_title(
                    msp, original_length, original_width, output_file)

                # Добавляем список деталей БЕЗ имени файла
                # Не передаем имя файла!
                add_details_list(msp, original_width, details_list)

                # Сохраняем файл
                doc.saveas(output_file)
                logger.info(f"Сохранен файл: {output_file}")
                layout_count += 1

                # Добавляем контейнер в финальный упаковщик
                final_packer.add_bin(length_with_margin,
                                     width_with_margin, bid=bin_counter)

                # Добавляем все детали в финальный упаковщик
                for rect in packer[0]:
                    final_packer.add_rect(rect.width, rect.height, rect.rid)

                bin_counter += 1

            except Exception as e:
                logger.error(
                    f"Ошибка при создании DXF для контейнера {container_id}: {str(e)}")
                import traceback
                logger.error(traceback.format_exc())

        # Устанавливаем финальный упаковщик для этой комбинации материал/толщина
        packers_by_material[material_key] = final_packer

        # Подсчитываем количество использованных листов
        total_used_sheets += used_full_sheets

        used_sheets_counter[(thickness, material)] += used_full_sheets
        if used_remnant_ids:
            all_used_remnant_ids.update(str(rid) for rid in used_remnant_ids)

    updated_materials_df, remnant_metrics = remnants_manager.process_packing_results(
        materials_df,
        sheets_registry,
        used_sheets_counter,
        all_used_remnant_ids,
        output_dir,
    )

    if remnant_metrics.get("updated_materials_saved"):
        logger.info(
            f"Оновлена таблиця матеріалів збережена у {remnant_metrics['updated_materials_path']}")
    else:
        logger.warning("Не вдалося зберегти оновлену таблицю матеріалів")

    logger.info(
        f"Упаковка завершена. Всего листов: {total_used_sheets}, карт раскроя: {layout_count}")

    return packers_by_material, total_used_sheets, layout_count
