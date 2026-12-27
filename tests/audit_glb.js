// tests/audit_glb.js — Static GLB Binary Integrity, Pivot (min.y) & Triangle Budget Auditor
// Reads layout.json at runtime and audits all 30 required .glb assets in assets/models/
const fs = require('fs');
const path = require('path');

function getCategoryBudget(fileName, budgets) {
  if (fileName === 'command_center.glb') return budgets.command_center_max;
  if (['walker.glb', 'runner.glb', 'chubby.glb', 'spitter.glb'].includes(fileName)) return budgets.infected_unit_max;
  if (['ranger.glb', 'soldier.glb', 'sniper.glb', 'pyro_mech.glb'].includes(fileName)) return budgets.friendly_unit_max;
  if (['wall_wood.glb', 'wall_stone.glb', 'tesla_tower.glb'].includes(fileName)) return budgets.wall_1x1_max;
  return budgets.building_standard_max;
}

function parseGlbMetrics(filePath) {
  const buf = fs.readFileSync(filePath);
  if (buf.length < 20) {
    return { validMagic: false, error: 'File too small' };
  }
  const magic = buf.toString('ascii', 0, 4);
  const version = buf.readUInt32LE(4);
  if (magic !== 'glTF' || version !== 2) {
    return { validMagic: false, error: `Invalid header magic=${magic} version=${version}` };
  }
  const jsonLen = buf.readUInt32LE(12);
  const jsonType = buf.readUInt32LE(16);
  if (jsonType !== 0x4E4F534A) {
    return { validMagic: false, error: 'First chunk is not JSON' };
  }
  const jsonStr = buf.toString('utf8', 20, 20 + jsonLen);
  const gltf = JSON.parse(jsonStr);

  const accessors = gltf.accessors || [];
  const meshes = gltf.meshes || [];
  const nodes = gltf.nodes || [];

  // Compute node world translation Y (simple parent chain) for accurate min.y
  const parentMap = new Map();
  nodes.forEach((n, i) => {
    if (n.children) n.children.forEach((c) => parentMap.set(c, i));
  });
  function getNodeWorldY(nodeIdx) {
    let y = 0;
    let cur = nodeIdx;
    let guard = 0;
    while (cur !== undefined && guard++ < 32) {
      const nd = nodes[cur];
      if (nd && nd.translation) y += nd.translation[1];
      if (nd && nd.matrix && nd.matrix.length === 16) y += nd.matrix[13];
      cur = parentMap.get(cur);
    }
    return y;
  }

  const meshNodeY = new Map();
  nodes.forEach((n, i) => {
    if (n.mesh !== undefined) {
      meshNodeY.set(n.mesh, getNodeWorldY(i));
    }
  });

  let minY = Infinity;
  let maxY = -Infinity;
  let totalTriangles = 0;

  meshes.forEach((mesh, mi) => {
    const offsetY = meshNodeY.has(mi) ? meshNodeY.get(mi) : 0;
    (mesh.primitives || []).forEach((prim) => {
      if (prim.attributes && prim.attributes.POSITION !== undefined) {
        const posAcc = accessors[prim.attributes.POSITION];
        if (posAcc && posAcc.min && posAcc.max) {
          minY = Math.min(minY, posAcc.min[1] + offsetY);
          maxY = Math.max(maxY, posAcc.max[1] + offsetY);
        }
      }
      const mode = prim.mode === undefined ? 4 : prim.mode;
      if (mode === 4) {
        if (prim.indices !== undefined) {
          const idxAcc = accessors[prim.indices];
          if (idxAcc) totalTriangles += Math.floor(idxAcc.count / 3);
        } else if (prim.attributes && prim.attributes.POSITION !== undefined) {
          const posAcc = accessors[prim.attributes.POSITION];
          if (posAcc) totalTriangles += Math.floor(posAcc.count / 3);
        }
      }
    });
  });

  return {
    validMagic: true,
    sizeBytes: buf.length,
    minY: Number.isFinite(minY) ? Number(minY.toFixed(4)) : null,
    maxY: Number.isFinite(maxY) ? Number(maxY.toFixed(4)) : null,
    triangles: totalTriangles,
  };
}

function auditAllGlb(projectRoot = path.join(__dirname, '..')) {
  const layout = JSON.parse(fs.readFileSync(path.join(projectRoot, 'layout.json'), 'utf8'));
  const modelsDir = path.join(projectRoot, layout.blender_asset_manifest.output_dir);
  const budgets = layout.blender_asset_manifest.triangle_budgets;

  const requiredSet = new Set();
  Object.values(layout.buildings).forEach((b) => {
    if (b.glb) requiredSet.add(b.glb);
    if (b.ruin_glb) requiredSet.add(b.ruin_glb);
  });
  Object.values(layout.units.friendly).forEach((u) => requiredSet.add(u.glb));
  Object.values(layout.units.infected).forEach((u) => requiredSet.add(u.glb));
  layout.blender_asset_manifest.instanced_models.forEach((m) => requiredSet.add(m));

  const requiredFiles = Array.from(requiredSet).sort();
  const details = [];
  let missingCount = 0;
  let pivotFailCount = 0;
  let budgetFailCount = 0;
  let magicFailCount = 0;

  for (const fileName of requiredFiles) {
    const fullPath = path.join(modelsDir, fileName);
    const budget = getCategoryBudget(fileName, budgets);
    if (!fs.existsSync(fullPath)) {
      missingCount++;
      details.push({ file: fileName, exists: false, budget, pass: false, reason: 'MISSING' });
      continue;
    }
    const m = parseGlbMetrics(fullPath);
    const pivotOk = m.minY !== null && Math.abs(m.minY) <= 0.02;
    const budgetOk = m.triangles > 0 && m.triangles <= budget;
    if (!m.validMagic) magicFailCount++;
    if (!pivotOk) pivotFailCount++;
    if (!budgetOk) budgetFailCount++;
    details.push({
      file: fileName,
      exists: true,
      validMagic: m.validMagic,
      minY: m.minY,
      maxY: m.maxY,
      triangles: m.triangles,
      budget,
      pivotOk,
      budgetOk,
      pass: Boolean(m.validMagic && pivotOk && budgetOk),
    });
  }

  return {
    requiredCount: requiredFiles.length,
    foundCount: requiredFiles.length - missingCount,
    missingCount,
    magicFailCount,
    pivotFailCount,
    budgetFailCount,
    allPassed: missingCount === 0 && magicFailCount === 0 && pivotFailCount === 0 && budgetFailCount === 0,
    details,
  };
}

if (require.main === module) {
  const report = auditAllGlb();
  console.log(JSON.stringify(report, null, 2));
  process.exit(report.allPassed ? 0 : 1);
}

module.exports = { auditAllGlb };
