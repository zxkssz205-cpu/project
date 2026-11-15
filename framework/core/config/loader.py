# -*- coding: utf-8 -*-
import os
import importlib
import inspect
import logging

logger = logging.getLogger(__name__)

def load_plugins_dynamically(directory_path: str, base_package: str, base_class=None) -> dict:
    """
    Scans directory_path recursively for python files, imports them, and returns a dictionary of
    registered classes (subclasses of base_class if specified).
    """
    plugins = {}
    from pathlib import Path
    
    base_dir = Path(directory_path).resolve()
    if not base_dir.exists():
        logger.warning(f"[Loader] Directory {base_dir} does not exist.")
        return plugins

    for root, dirs, files in os.walk(base_dir):
        # Skip __pycache__ directories
        if '__pycache__' in dirs:
            dirs.remove('__pycache__')
            
        for file_name in files:
            if file_name.endswith('.py') and not file_name.startswith('__') and file_name not in ('base.py', 'locustfile.py'):
                file_path = Path(root) / file_name
                rel_path = file_path.relative_to(base_dir)
                module_parts = list(rel_path.parts[:-1]) + [rel_path.stem]
                sub_package_path = ".".join(module_parts)
                full_module_path = f"{base_package}.{sub_package_path}"
                try:
                    module = importlib.import_module(full_module_path)
                    # فحص الكلاسات بداخل الموديول المستورد
                    for name, obj in inspect.getmembers(module, inspect.isclass):
                        # التأكد من أن الكلاس معرّف داخل هذا الموديول وليس مستورداً من الخارج
                        if obj.__module__ == full_module_path:
                            if base_class is None or (issubclass(obj, base_class) and obj is not base_class):
                                # نستخدم اسم الكلاس مصغراً أو سمة معينة كمعرف
                                plugin_key = getattr(obj, 'name', obj.__name__.lower())
                                plugins[plugin_key] = obj
                                logger.debug(f"[Loader] Successfully loaded dynamic plugin: {name} as key '{plugin_key}'")
                except Exception as e:
                    logger.error(f"[Loader] Failed to import module {full_module_path}: {e}")

    logger.info(f"[Loader] Dynamic scan of {directory_path} completed. Found {len(plugins)} classes.")
    return plugins
