# Estúdio Open-Source de Modelagem 3D de Casas (`3Dmodels`)

Plataforma 100% aberta e gratuita para transformar especificações arquitetônicas (ou levantamentos de fotos/vídeos) em **maquetes 3D fotorrealistas (`.blend` + Cycles OptiX)**, **modelos OpenBIM (`.ifc`)**, **vídeos comerciais (`MP4`)** e **Tours 2D/3D Interativos no navegador (`Three.js`)**.

> **Privacidade & Segurança:** Nenhuma foto real de clientes, rostos, placas de veículos ou arquivos pessoais é versionada neste repositório. Todos os renders e tours exibidos são 100% sintéticos (3D) e higienizados sem metadados EXIF via `scripts/sanitize_privacy.py`.

---

## Para Corretores de Imóveis & Pessoas Leigas (1 Clique — Zero Código)

- **`Abrir_Tour_3D.bat`** — Dê duplo clique para abrir o **Estúdio 2D/3D Interativo** da Casa 01 direto no navegador (com planta em corte, áreas em m², atmosferas **Dia / Golden / Blue Hour**, simulador de cores, móveis arrastáveis, trena e modo passeio).
- **`Abrir_Guia_do_Corretor.bat`** — Abre o **Guia Ilustrado do Corretor** (`docs/Guia_do_Corretor.html`) com manual visual de botões, frases prontas para IA e botão **Imprimir / Salvar em PDF**.
- **`docs/CHECKLIST_CAPTACAO_IMOVEL.html`** — Folha prática de 1 página (imprimível ou interativa no celular) para captar fotos e vídeo de novos imóveis em 5 minutos.
- **`docs/GUIA_DO_CORRETOR.md`** — Versão em texto Markdown do manual completo.
- **`projects/casa_01/output/commercial/`** — Renders comerciais (*Golden Hour* & *Blue Hour*) e vídeo Reel `casa_01_reel_bluehour.mp4` prontos para portais e redes sociais.

---

## Para Uso Técnico, Skill Reutilizável & Reprodução Completa

### Requisitos (100% Open-Source)
- **Blender 4.5 LTS** (com suporte GPU Cycles OptiX/CUDA ou CPU)
- **Python 3.11+** (`ifcopenshell`, `trimesh`, `shapely`, `pillow`, `numpy`)
- **Node.js 20+** (`npm`) e **FFmpeg** (opcional para vídeo Reel MP4)

### Como reconstruir os ativos 3D (.blend, .glb, .ifc e texturas CC0) do zero
```powershell
# 1. Baixar HDRIs e texturas PBR 2K gratuitas (CC0 via Poly Haven API)
python -m arch_kit.assets_cc0

# 2. Gerar modelo 3D, renders comerciais (Dia/Golden/Blue Hour), .blend, .glb e Reel MP4
blender --background --python projects/casa_01/build_house.py

# 3. Exportar OpenBIM IFC4
python -m arch_kit.ifc_exporter projects/casa_01/casa_01_spec.json projects/casa_01/output/casa_01.ifc

# 4. Copiar GLB e HDRIs para o visualizador web e iniciar o Estúdio 3D
Copy-Item projects/casa_01/output/casa_01.glb viewer/public/models/casa_01.glb -Force
Copy-Item assets_cc0/hdris/*_1k.hdr viewer/public/hdris/ -Force
npm --prefix viewer install
npm --prefix viewer run dev
```

### Estrutura do Repositório
- **Skill Oficial Antigravity:** `.agents/skills/3d-house-arch-modeling/SKILL.md` (também instalável globalmente em `~/.gemini/config/skills/3d-house-arch-modeling/`).
- **Biblioteca Arquitetônica (`arch_kit/`):** `assets_cc0.py`, `bmesh_utils.py`, `materials.py`, `elements.py`, `cinematic.py`, `render_qa.py`, `ifc_exporter.py`.
- **Projeto Exemplo (`projects/casa_01/`):** `casa_01_spec.json` (SSOT métrico), `build_house.py`, `output/casa_01.ifc`, `output/qa_renders/`, `output/commercial/`.
- **Visualizador Interativo (`viewer/`):** `Vite + Three.js` (`RGBELoader`, `PMREMGenerator`, `UnrealBloomPass`).
- **Auditoria de Privacidade (`scripts/sanitize_privacy.py`):** remove metadados EXIF de imagens e verifica ausência de PII/caminhos locais antes de cada commit.
