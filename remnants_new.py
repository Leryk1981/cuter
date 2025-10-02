"""
Новий модуль для управління залишками.
Містить логіку розрахунку залишків за пріоритетними правилами та оновлення
таблиці матеріалів, що була перенесена з `packing_v4.py`.
"""

import os
import pandas as pd
import logging
from typing import List, Tuple, Dict, Any, Set

logger = logging.getLogger(__name__)


class NewRemnantsManager:
    """
    Обробляє результати розкрою для точного розрахунку та оновлення залишків.
    """

    def __init__(
        self,
        margin: float = 6.0,
        min_remnant_len: float = 1000.0,
        min_remnant_wid: float = 60.0,
        door_remnant_len: float = 1900.0,
        door_remnant_wid: float = 800.0,
    ):
        self.margin = margin
        self.min_remnant_len = min_remnant_len
        self.min_remnant_wid = min_remnant_wid
        self.door_remnant_len = door_remnant_len
        self.door_remnant_wid = door_remnant_wid

    def _calculate_remnants_from_placements(
        self,
        sheet_length: float,
        sheet_width: float,
        placed_rects: list,
    ) -> tuple[list[dict[str, float]], dict]:
        """
        Розраховує залишки на основі пріоритетної логіки гільйотинного різу.
        Повертає залишки та інформацію про різ.
        """
        bw = float(sheet_length) - 2 * float(self.margin)
        bh = float(sheet_width) - 2 * float(self.margin)

        if not placed_rects:
            rem_w, rem_h = sheet_length, sheet_width
            if max(rem_w, rem_h) >= self.min_remnant_len and min(rem_w, rem_h) >= self.min_remnant_wid:
                return [{"x": 0, "y": 0, "width": rem_w, "height": rem_h}], {"cut_type": None, "cut_lines": []}
            return [], {"cut_type": None, "cut_lines": []}

        used_max_x = max(r.x + r.width for r in placed_rects)
        used_max_y = max(r.y + r.height for r in placed_rects)

        # --- Коректний розрахунок залишків на основі гільйотинних різів ---
        # Розрахунок ведеться в абсолютних координатах листа (0,0 - лівий нижній кут)

        # Координати правого верхнього кута обмежувальної рамки деталей в системі координат листа
        cut_x = self.margin + used_max_x
        cut_y = self.margin + used_max_y

        # --- ВАРІАНТ 1: Перший різ - вертикальний ---
        # Створює головний залишок праворуч (r1_main) і вторинний залишок зверху в лівій частині (r1_secondary)

        # Головний залишок (права частина листа)
        r1_main_w = sheet_length - cut_x
        r1_main_h = sheet_width
        r1_main = (r1_main_w, r1_main_h, cut_x, 0)

        # Вторинний залишок (верхня частина лівого блоку)
        r1_secondary_w = cut_x
        r1_secondary_h = sheet_width - cut_y
        r1_secondary = (r1_secondary_w, r1_secondary_h, 0, cut_y)

        # --- ВАРІАНТ 2: Перший різ - горизонтальний ---
        # Створює головний залишок зверху (r2_main) і вторинний залишок праворуч в нижній частині (r2_secondary)

        # Головний залишок (верхня частина листа)
        r2_main_w = sheet_length
        r2_main_h = sheet_width - cut_y
        r2_main = (r2_main_w, r2_main_h, 0, cut_y)

        # Вторинний залишок (права частина нижнього блоку)
        r2_secondary_w = sheet_length - cut_x
        r2_secondary_h = cut_y
        r2_secondary = (r2_secondary_w, r2_secondary_h, cut_x, 0)

        logger.debug(
            f"Sheet {int(sheet_length)}x{int(sheet_width)}: "
            f"Cut1 (Vert): main={int(r1_main[0])}x{int(r1_main[1])}, "
            f"sec={int(r1_secondary[0])}x{int(r1_secondary[1])}. "
            f"Cut2 (Horiz): main={int(r2_main[0])}x{int(r2_main[1])}, "
            f"sec={int(r2_secondary[0])}x{int(r2_secondary[1])}."
        )

        def get_valid_remnants(remnants_to_check: list[tuple]):
            valid = []
            for w, h, x, y in remnants_to_check:
                if w <= 0 or h <= 0: continue
                L, W = (w, h) if w >= h else (h, w)
                if L >= self.min_remnant_len and W >= self.min_remnant_wid:
                    is_door = (L >= self.door_remnant_len and W >= self.door_remnant_wid)
                    valid.append({"x": x, "y": y, "width": w, "height": h, "L": L, "W": W, "is_door": is_door})
            return valid

        valid_remnants_cut1 = get_valid_remnants([r1_main, r1_secondary])
        valid_remnants_cut2 = get_valid_remnants([r2_main, r2_secondary])

        # --- Застосування правил пріоритету ---
        cut1_has_door = any(r['is_door'] for r in valid_remnants_cut1)
        cut2_has_door = any(r['is_door'] for r in valid_remnants_cut2)

        chosen_remnants = []
        chosen_cut_type = None
        cut_lines = []
        if cut1_has_door and not cut2_has_door:
            chosen_remnants = valid_remnants_cut1
            chosen_cut_type = "vertical"
            cut_lines = [{"type": "vertical", "x": cut_x, "y1": 0, "y2": sheet_width}]
            logger.debug("Обрано вертикальний різ (пріоритет дверної накладки)")
        elif cut2_has_door and not cut1_has_door:
            chosen_remnants = valid_remnants_cut2
            chosen_cut_type = "horizontal"
            cut_lines = [{"type": "horizontal", "y": cut_y, "x1": 0, "x2": sheet_length}]
            logger.debug("Обрано горизонтальний різ (пріоритет дверної накладки)")
        elif cut1_has_door and cut2_has_door:
            door1_area = max(r['L'] * r['W'] for r in valid_remnants_cut1 if r['is_door'])
            door2_area = max(r['L'] * r['W'] for r in valid_remnants_cut2 if r['is_door'])
            if door1_area >= door2_area:
                chosen_remnants = valid_remnants_cut1
                chosen_cut_type = "vertical"
                cut_lines = [{"type": "vertical", "x": cut_x, "y1": 0, "y2": sheet_width}]
                logger.debug(f"Обрано вертикальний різ (більша площа дверної накладки: {door1_area} >= {door2_area})")
            else:
                chosen_remnants = valid_remnants_cut2
                chosen_cut_type = "horizontal"
                cut_lines = [{"type": "horizontal", "y": cut_y, "x1": 0, "x2": sheet_length}]
                logger.debug(f"Обрано горизонтальний різ (більша площа дверної накладки: {door2_area} > {door1_area})")
        else:
            # Правило 3.2: Пріоритет для різу, що зберігає ширший головний залишок.
            main_rem_1 = next((r for r in valid_remnants_cut1 if abs(r['height'] - sheet_width) < 1), None)
            main_rem_2 = next((r for r in valid_remnants_cut2 if abs(r['width'] - sheet_length) < 1), None)

            w1 = main_rem_1['W'] if main_rem_1 else 0
            w2 = main_rem_2['W'] if main_rem_2 else 0

            if w1 > 0 and w1 >= w2:
                logger.debug(f"Обрано вертикальний різ (головний залишок ширший: {w1} >= {w2})")
                chosen_remnants = valid_remnants_cut1
                chosen_cut_type = "vertical"
                cut_lines = [{"type": "vertical", "x": cut_x, "y1": 0, "y2": sheet_width}]
            elif w2 > 0:
                logger.debug(f"Обрано горизонтальний різ (головний залишок ширший: {w2} > {w1})")
                chosen_remnants = valid_remnants_cut2
                chosen_cut_type = "horizontal"
                cut_lines = [{"type": "horizontal", "y": cut_y, "x1": 0, "x2": sheet_length}]
            else:
                area1 = sum(r['L'] * r['W'] for r in valid_remnants_cut1)
                area2 = sum(r['L'] * r['W'] for r in valid_remnants_cut2)
                logger.debug(f"Головні залишки невалідні. Вибір за площею вторинних: {area1} vs {area2}")
                if area1 >= area2:
                    chosen_remnants = valid_remnants_cut1
                    chosen_cut_type = "vertical"
                    cut_lines = [{"type": "vertical", "x": cut_x, "y1": 0, "y2": sheet_width}]
                else:
                    chosen_remnants = valid_remnants_cut2
                    chosen_cut_type = "horizontal"
                    cut_lines = [{"type": "horizontal", "y": cut_y, "x1": 0, "x2": sheet_length}]

        remnants = [{"x": round(r["x"]), "y": round(r["y"]), "width": round(r["width"]), "height": round(r["height"])} for r in chosen_remnants]
        cut_info = {"cut_type": chosen_cut_type, "cut_lines": cut_lines, "remnants": remnants}
        return remnants, cut_info

    def process_packing_results(
        self,
        materials_df: pd.DataFrame,
        sheets_registry: Dict[int, Dict[str, Any]],
        used_sheets_counter: Dict[Tuple[float, str], int],
        used_remnant_ids: Set[str],
        output_dir: str,
    ) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """
        Оновлює таблицю матеріалів на основі результатів розкрою.
        """
        metrics = {}
        updated_materials_df = materials_df.copy()

        # 1. Розрахунок нових залишків
        final_new_remnants = []
        for sid, sheet_data in sheets_registry.items():
            key = sheet_data["key"]
            Ls, Ws = sheet_data["sheet_length"], sheet_data["sheet_width"]
            
            class P: pass
            placed_objs = []
            # ВИПРАВЛЕНО: розпаковуємо 5 значень (x, y, w, h, rid), оскільки placements тепер містить rid.
            # rid ігнорується (*_), бо він не потрібен для розрахунку геометрії.
            for (x, y, w, h, *_) in sheet_data.get("placements", []):
                p = P(); p.x=x; p.y=y; p.width=w; p.height=h; placed_objs.append(p)

            remnant_dicts, cut_info = self._calculate_remnants_from_placements(Ls, Ws, placed_objs)

            # Зберігаємо інформацію про різ в sheets_registry
            if cut_info["cut_type"]:
                sheets_registry[sid]["cut_info"] = cut_info

            for rem_dict in remnant_dicts:
                Lr = max(rem_dict["width"], rem_dict["height"])
                Wr = min(rem_dict["width"], rem_dict["height"])
                final_new_remnants.append({
                    "thickness_mm": key[0],
                    "material": key[1],
                    "sheet_length_mm": int(round(Lr)),
                    "sheet_width_mm": int(round(Wr)),
                    "total_quantity": 1,
                    "is_remnant": True,
                    "remnant_id": None,
                })
        metrics["final_new_remnants_count"] = len(final_new_remnants)

        # 2. Оновлення таблиці
        if "is_remnant" not in updated_materials_df.columns:
            updated_materials_df["is_remnant"] = False
        if "remnant_id" not in updated_materials_df.columns:
            updated_materials_df["remnant_id"] = None

        # 2.1. Зменшення кількості цілих листів
        for (thk, mat), cnt in used_sheets_counter.items():
            mask_full = (
                (updated_materials_df["is_remnant"] == False) &
                (updated_materials_df["material"].astype(str).str.upper() == str(mat).upper()) &
                (updated_materials_df["thickness_mm"].astype(float) == float(thk))
            )
            idxs = list(updated_materials_df[mask_full].index)
            remaining = int(cnt)
            for idx in idxs:
                if remaining <= 0: break
                qty = int(updated_materials_df.at[idx, "total_quantity"])
                deduct = min(qty, remaining)
                updated_materials_df.at[idx, "total_quantity"] = max(0, qty - deduct)
                remaining -= deduct

        # 2.2. Видалення використаних залишків
        if used_remnant_ids:
            used_rids_str = {str(x) for x in used_remnant_ids}
            mask_used = (
                (updated_materials_df["is_remnant"] == True) &
                (updated_materials_df["remnant_id"].astype(str).isin(used_rids_str))
            )
            updated_materials_df = updated_materials_df.loc[~mask_used].copy()

        # 2.3. Присвоєння ID новим залишкам
        max_id = 0
        try:
            existing_ids = pd.to_numeric(
                updated_materials_df.loc[updated_materials_df["is_remnant"] == True, "remnant_id"],
                errors="coerce"
            ).dropna()
            if not existing_ids.empty:
                max_id = int(existing_ids.max())
        except Exception:
            max_id = 0
        
        next_id = max_id
        for r in final_new_remnants:
            next_id += 1
            r["remnant_id"] = int(next_id)

        # 2.4. Додавання нових залишків
        if final_new_remnants:
            df_new = pd.DataFrame([r for r in final_new_remnants if r])
            if not df_new.empty:
                updated_materials_df = pd.concat([updated_materials_df, df_new], ignore_index=True)

                # Оновлюємо cut_info в sheets_registry з реальними ID залишків
                for sid, sheet_data in sheets_registry.items():
                    if "cut_info" in sheet_data and sheet_data["cut_info"].get("remnants"):
                        cut_info = sheet_data["cut_info"]
                        key = sheet_data["key"]
                        # Знаходимо залишки цього листа в final_new_remnants
                        sheet_remnants = [r for r in final_new_remnants if r["thickness_mm"] == key[0] and r["material"] == key[1]]
                        # Сопоставляємо за розмірами
                        for i, rem in enumerate(cut_info["remnants"]):
                            Lr = max(rem["width"], rem["height"])
                            Wr = min(rem["width"], rem["height"])
                            # Знаходимо відповідний залишок в sheet_remnants
                            for sr in sheet_remnants:
                                if (abs(sr["sheet_length_mm"] - Lr) < 1 and abs(sr["sheet_width_mm"] - Wr) < 1) or \
                                   (abs(sr["sheet_length_mm"] - Wr) < 1 and abs(sr["sheet_width_mm"] - Lr) < 1):
                                    rem["id"] = sr["remnant_id"]
                                    break

        # 3. Збереження
        output_path = os.path.join(output_dir, "updated_materials.csv")
        # Явно задаємо порядок колонок для відповідності вимогам
        final_columns = [
            "material",
            "thickness_mm",
            "sheet_length_mm",
            "sheet_width_mm",
            "total_quantity",
            "is_remnant",
            "remnant_id"
        ]
        updated_materials_df = updated_materials_df.reindex(columns=final_columns)
        try:
            updated_materials_df.to_csv(output_path, sep=';', index=False, encoding='utf-8')
            metrics["updated_materials_saved"] = True
            metrics["updated_materials_path"] = output_path
        except PermissionError:
            import time
            alt_path = os.path.join(output_dir, f"updated_materials_{int(time.time())}.csv")
            updated_materials_df.to_csv(alt_path, sep=';', index=False, encoding='utf-8')
            metrics["updated_materials_saved"] = True
            metrics["updated_materials_path"] = alt_path
            metrics["updated_materials_warning"] = f"Permission denied for {output_path}; wrote {alt_path}"
        except Exception as e:
            logger.error(f"Помилка при оновленні таблиці матеріалів: {e}")
            metrics["updated_materials_saved"] = False
            metrics["updated_materials_error"] = str(e)
            raise e

        return updated_materials_df, metrics
