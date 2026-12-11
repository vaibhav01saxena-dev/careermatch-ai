# Third-Party Notices and Licenses

CareerMatch AI is licensed under the **GNU Affero General Public License v3.0 (AGPL-3.0)** (see [LICENSE](LICENSE)). Source code is publicly available at <https://github.com/vaibhav01saxena-dev/careermatch-ai>.

This project incorporates or relies on the following third-party software, models, and assets:

## Backend Dependencies
- **PyMuPDF (`PyMuPDF`)** — Dual-licensed under **AGPL-3.0** or Artifex Commercial License. Used under AGPL-3.0.
- **FastAPI / Starlette / Pydantic** — MIT License.
- **Uvicorn** — BSD-3-Clause License.
- **SQLAlchemy / Alembic** — MIT License.
- **Scikit-learn / NumPy / SciPy** — BSD-3-Clause License.
- **ONNX Runtime** — MIT License.
- **Hugging Face `tokenizers` / `huggingface-hub`** — Apache-2.0 License.

## Pretrained Model
- **`sentence-transformers/all-MiniLM-L6-v2`** — Apache-2.0 License (downloaded at setup/build time via `scripts/download_model.py`; weights are excluded from this repository).

## Frontend Dependencies & Assets
- **React / React DOM / Vite / Tailwind CSS / Axios / Recharts** — MIT License.
- **Lucide React (`lucide-react`)** — ISC License.
- **Typography**: System font stacks and Google Fonts (`Instrument Serif`, `Inter`, `JetBrains Mono` — SIL Open Font License 1.1 when loaded).
