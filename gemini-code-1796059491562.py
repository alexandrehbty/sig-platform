from pathlib import Path

ROOT = Path(__file__).resolve().parent

DIRECTORIES = [
    "backend/app/routers",
    "backend/app/services",
    "backend/alembic/versions",
    "backend/tests",
    "frontend/src/api",
    "frontend/src/components",
    "frontend/src/hooks",
    "frontend/src/lib",
    "frontend/src/__tests__",
    "frontend/e2e",
    ".github/workflows",
]

FILES = [
    # Racine
    "docker-compose.yml",
    "render.yaml",
    ".env.example",
    ".gitignore",
    "README.md",
    ".github/workflows/ci.yml",
    # Backend - Configuration & Docker
    "backend/Dockerfile",
    "backend/.dockerignore",
    "backend/pyproject.toml",
    "backend/alembic.ini",
    "backend/alembic/env.py",
    # Backend - Application
    "backend/app/__init__.py",
    "backend/app/main.py",
    "backend/app/config.py",
    "backend/app/database.py",
    "backend/app/models.py",
    "backend/app/schemas.py",
    "backend/app/security.py",
    "backend/app/middleware.py",
    "backend/app/exceptions.py",
    # Backend - Routeurs
    "backend/app/routers/__init__.py",
    "backend/app/routers/ogc_core.py",
    "backend/app/routers/ogc_features.py",
    "backend/app/routers/analysis.py",
    # Backend - Services
    "backend/app/services/__init__.py",
    "backend/app/services/spatial_ops.py",
    "backend/app/services/parcelles.py",
    "backend/app/services/analysis.py",
    # Backend - Tests
    "backend/tests/__init__.py",
    "backend/tests/conftest.py",
    "backend/tests/test_spatial_ops.py",
    "backend/tests/test_ogc_features.py",
    "backend/tests/test_security.py",
    "backend/tests/test_api.py",
    # Frontend - Racine
    "frontend/.env.example",
    "frontend/index.html",
    "frontend/package.json",
    "frontend/tsconfig.json",
    "frontend/vite.config.ts",
    # Frontend - Sources
    "frontend/src/main.tsx",
    "frontend/src/App.tsx",
    "frontend/src/api/client.ts",
    "frontend/src/api/types.ts",
    "frontend/src/components/MapView.tsx",
    "frontend/src/components/DrawControl.tsx",
    "frontend/src/components/ParcelleForm.tsx",
    "frontend/src/components/BufferPanel.tsx",
    "frontend/src/components/ApiStatusBanner.tsx",
    "frontend/src/hooks/useParcelles.ts",
    "frontend/src/hooks/useCreateParcelle.ts",
    "frontend/src/hooks/useBufferAnalysis.ts",
    "frontend/src/lib/bbox.ts",
    "frontend/src/__tests__/bbox.test.ts",
    "frontend/src/__tests__/client.test.ts",
    "frontend/src/__tests__/useParcelles.test.ts",
]


def main() -> None:
    created_dirs = 0
    created_files = 0

    for rel_dir in DIRECTORIES:
        dir_path = ROOT / rel_dir
        if not dir_path.exists():
            dir_path.mkdir(parents=True, exist_ok=True)
            created_dirs += 1

    for rel_file in FILES:
        file_path = ROOT / rel_file
        file_path.parent.mkdir(parents=True, exist_ok=True)
        if not file_path.exists():
            file_path.touch()
            created_files += 1

    print(f"Terminé : {created_dirs} dossier(s) et {created_files} fichier(s) créé(s).")


if __name__ == "__main__":
    main()