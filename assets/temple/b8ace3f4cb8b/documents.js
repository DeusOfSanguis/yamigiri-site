/* Привязка документов, реестра и якорей к загруженной сцене.
   COL_* скрываются и не участвуют в выборе. Декоративные книги не входят в picks. */
export function createDocuments(roots, manifest) {
  "use strict";
  var manifests = manifest || {};
  var anchors = new Map();
  var picks = new Map();
  var nodeByName = new Map();
  var proxyNodes = [];
  var missingAnchors = [];
  var missingItems = [];

  roots.forEach(function (root) {
    if (!root || !root.traverse) return;
    root.traverse(function (obj) {
      var name = obj.name || "";
      if (name) {
        if (!nodeByName.has(name)) nodeByName.set(name, obj);
      }
      if (name.indexOf("COL_") === 0) {
        obj.visible = false;
        proxyNodes.push(obj);
      }
      if (name.indexOf("DOC_") === 0) {
        var slug = (obj.userData && obj.userData.slug) || name.slice(4);
        anchors.set(slug, obj);
      }
    });
  });

  var expected = [];
  (manifests.documents || []).forEach(function (doc) {
    expected.push({ slug: doc.slug, itemNode: doc.itemNode || ("Item_" + doc.slug), anchor: doc.anchor || ("DOC_" + doc.slug) });
  });
  if (manifests.registry) {
    var reg = manifests.registry;
    expected.push({
      slug: reg.slug || "registry",
      itemNode: reg.itemNode || "Item_registry",
      anchor: reg.anchor || "DOC_registry",
    });
  }

  expected.forEach(function (entry) {
    if (!anchors.has(entry.slug)) missingAnchors.push(entry.anchor || ("DOC_" + entry.slug));
    var itemNode = nodeByName.get(entry.itemNode);
    if (!itemNode) {
      missingItems.push(entry.itemNode);
      return;
    }
    var targets = [];
    itemNode.traverse(function (obj) {
      if (!obj.isMesh) return;
      if (obj.name && obj.name.indexOf("COL_") === 0) return;
      obj.userData._docSlug = entry.slug;
      targets.push(obj);
    });
    if (!targets.length) {
      missingItems.push(entry.itemNode);
      return;
    }
    picks.set(entry.slug, targets);
  });

  var allTargets = [];
  picks.forEach(function (list) {
    list.forEach(function (obj) { allTargets.push(obj); });
  });

  function hitTest(raycaster) {
    if (!allTargets.length) return null;
    var hits = raycaster.intersectObjects(allTargets, false);
    if (!hits.length) return null;
    var hit = hits[0];
    var slug = hit.object && hit.object.userData ? hit.object.userData._docSlug : null;
    if (!slug) return null;
    return { slug: slug, point: hit.point, distance: hit.distance, object: hit.object };
  }

  function getAnchor(slug) {
    return anchors.get(slug) || null;
  }

  return {
    anchors: anchors,
    picks: picks,
    nodeByName: nodeByName,
    proxyNodes: proxyNodes,
    missingAnchors: missingAnchors,
    missingItems: missingItems,
    hitTest: hitTest,
    getAnchor: getAnchor,
  };
}
