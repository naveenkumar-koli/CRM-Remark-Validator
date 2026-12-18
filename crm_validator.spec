# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller specification file for CRM Remark Quality Validator.
Optimized for minimal binary size and standalone Windows portability.
"""
import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

block_cipher = None

# Collect dynamic libraries for llama_cpp (C++ DLLs: llama.dll, ggml.dll, mtmd.dll, etc.)
llama_binaries = collect_dynamic_libs('llama_cpp')

# Collect required data files (dictionaries for pyspellchecker, sentence-transformers metadata)
spell_datas = collect_data_files('spellchecker')
st_datas = collect_data_files('sentence_transformers')

# Internal application assets (templates, static CSS/JS, and rules data)
app_datas = [
    ('app/templates', 'app/templates'),
    ('app/static', 'app/static'),
    ('app/data', 'app/data'),
] + spell_datas + st_datas

# Hidden imports required by Uvicorn, Pydantic, and ML runtimes
hidden_imports = [
    # Uvicorn internal modules
    'uvicorn.logging',
    'uvicorn.loops',
    'uvicorn.loops.auto',
    'uvicorn.protocols',
    'uvicorn.protocols.http',
    'uvicorn.protocols.http.auto',
    'uvicorn.protocols.websockets',
    'uvicorn.protocols.websockets.auto',
    'uvicorn.lifespans',
    'uvicorn.lifespans.on',
    'uvicorn.lifespans.off',

    # App & dependencies
    'pydantic_settings',
    'pydantic_core',
    'tokenizers',
    'sentencepiece',
    'safetensors',
    'openpyxl',
    'pandas',
    'multipart',
    'python_multipart',
    'llama_cpp',
    'sentence_transformers',
    'torch',
    'transformers',
    'scipy',
    'app.services.remark_editor',
    'app.services.remark_phrasing',
    'app.services.rewrite_verifier',
]

# Exclude heavy unused modules to reduce the output size as much as possible
excludes = [
    'pytest',
    '_pytest',
    'py',
    'pluggy',
    'iniconfig',
    'tkinter',
    'tcl',
    'Tkinter',
    '_tkinter',
    'matplotlib',
    'PIL',
    'Pillow',
    'IPython',
    'ipykernel',
    'jupyter',
    'notebook',
    'tensorboard',
]

a = Analysis(
    ['run_server.py'],
    pathex=['.'],
    binaries=llama_binaries,
    datas=app_datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# Single executable runner
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='crm_validater_v2',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='crm_validater_v2',
)
