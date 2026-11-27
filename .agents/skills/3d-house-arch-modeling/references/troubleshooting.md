# Troubleshooting & Lições Verificadas em Produção

## 1. Windows Python / WinGet Aliases no Sandbox
- **Sintoma:** `python.exe` ou `pip.exe` em `WindowsApps` retornam acesso negado.
- **Solução:** Criar `.venv` com `uv venv` apontando diretamente para o Python embutido do Blender (`C:\Program Files\Blender Foundation\Blender 4.5\4.5\python\bin\python.exe`), mantendo 100% de compatibilidade ABI com `Python 3.11.11`.

## 2. Descompactação de `.zip` no PowerShell Headless
- **Sintoma:** `Expand-Archive` falha com `Win32 0x5` no `Write-Progress`.
- **Solução:** Usar `zipfile.ZipFile` do Python ([extract_media.py](../scripts/extract_media.py)) ou `[System.IO.Compression.ZipFile]::ExtractToDirectory` do .NET.

## 3. OpenBIM IFC4 (`IfcOpenShell`) — `IfcSpace`
- **Sintoma:** `AttributeError: entity instance of type 'IFC4.IfcSpace' has no attribute 'ContainedInStructure'`.
- **Causa:** `IfcSpace` é um elemento espacial, não físico.
- **Solução:** Vincular `IfcSpace` ao pavimento com `aggregate.assign_object(products=[space], relating_object=storey)` e usar `spatial.assign_container` apenas para elementos físicos (`IfcWall`, `IfcSlab`, `IfcRoof`, `IfcDoor`, `IfcWindow`).

## 4. Conversão de Coordenadas Blender (Z-up) ↔ Three.js / glTF (Y-up)
- Ao exportar `.glb` com `export_yup=True`, qualquer ponto `(bx, by, bz)` do `house_spec.json` mapeia exatamente para Three.js como:
  - `x = bx`
  - `y = bz`
  - `z = -by`
- Sempre aplicar esta função `b2t(bx, by, bz)` em câmeras, rótulos de cômodos, luzes e spawn de móveis.

## 5. Erros Visuais Clássicos Detectados pelo Loop de QA
- **Câmera atrás do muro de divisa:** Sempre posicionar câmeras externas *dentro* dos limites `lot.x_min .. lot.x_max` (ou à frente de `lot.y_min`).
- **Cortina parecendo persiana:** Nunca modelar cortina de tecido como caixas separadas; gerar malha plissada senoidal contínua com `smooth=True`.
- **Revestimento incompleto ao redor de portas/janelas:** Cobrir também vergas (acima da janela/porta) e ombreiras laterais; nunca parar na altura do peitoril.
- **Vidro escuro/ruidoso em interiores Cycles:** Misturar `Principled BSDF` com `Transparent BSDF` controlado por `Light Path -> Is Shadow Ray`.
- **Z-fighting (faces piscando):** Deslocar revestimentos e pisos acabados `>= 0.008 m` da face estrutural da parede/laje.

## 6. Blender 4.5 Compositor API (Mudanças de Sockets)
- `CompositorNodeGlare`: usar `glare.inputs["Threshold"]`, `glare.inputs["Strength"]` e `glare.inputs["Size"]` (em vez de atributos legados `.threshold`/`.mix`).
- `CompositorNodeLensdist`: o socket de distorção chama-se `"Distortion"` (não `"Distort"`) e `"Fit"` está em `lens.inputs["Fit"]`.
- **glTF sem texturas procedurais:** Nós `TexNoise`/`TexWave` não vão para o `.glb`. Para o visualizador Three.js exibir texturas reais, usar mapas de imagem PBR 2K (`arch_kit/assets_cc0.py`) embalados no `.blend`/`.glb`.
