from flask import Flask, request, jsonify
from flask_cors import CORS
import pandas as pd
import json
from packing import pack_details_for_api
from utils import process_uploaded_files
from config import logger # Імпортуємо logger з config
# Ініціалізація Flask-додатку
app = Flask(__name__)
# Дозволяємо запити з будь-якого джерела (для розробки)
CORS(app)


def run_packing_process(parts_df, materials_df, settings):
    """
    Запускає процес розкрою і повертає результат.

    Args:
        parts_df (pd.DataFrame): DataFrame з деталями.
        materials_df (pd.DataFrame): DataFrame з матеріалами.
        settings (dict): Налаштування розкрою (відступ, різ).

    Returns:
        dict: Результат розкрою у форматі, сумісному з фронтендом.
    """
    print("Запуск процесу розкрою з налаштуваннями:", settings)
    logger.info(f"Налаштування розкрою: {settings}")
    logger.info(f"Отримані деталі (перші 5 рядків):\n{parts_df.head().to_string()}")
    logger.info(f"Отримані матеріали (перші 5 рядків):\n{materials_df.head().to_string()}")

    # Виклик реальної логіки розкрою
    layout_result = pack_details_for_api(parts_df, materials_df, settings)

    return layout_result


@app.route('/api/pack', methods=['POST'])
def pack_details():
    """
    API ендпоінт для запуску процесу розкрою.
    """
    try:
        if 'details_file' not in request.files or 'materials_file' not in request.files:
            return jsonify({"error": "Details or materials file is missing"}), 400

        logger.info("Отримано запит на /api/pack.")
        details_file = request.files['details_file']
        materials_file = request.files['materials_file']
        settings_str = request.form.get('settings', '{}')
        settings = json.loads(settings_str)

        logger.info(f"Завантажені файли: details_file='{details_file.filename}', materials_file='{materials_file.filename}'")
        logger.info(f"Отримані налаштування: {settings}")

        # Обробка завантажених файлів
        logger.info("Виклик process_uploaded_files...")
        details_df, materials_df = process_uploaded_files(details_file, materials_file)
        logger.info("process_uploaded_files завершено.")

        if details_df is None or materials_df is None:
            logger.error("process_uploaded_files повернув None для DataFrame.")
            return jsonify({"error": "Failed to process uploaded CSV files. Check file format and encoding."}), 400

        # Виклик основної логіки розкрою
        logger.info("Виклик run_packing_process...")
        layout_result = run_packing_process(details_df, materials_df, settings)
        logger.info("run_packing_process завершено.")

        return jsonify(layout_result)

    except Exception as e:
        import traceback
        logger.error(f"Помилка в API ендпоінті /api/pack: {e}\n{traceback.format_exc()}")
        return jsonify({"error": str(e)}), 500


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)