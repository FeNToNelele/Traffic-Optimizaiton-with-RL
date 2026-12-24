"""Files to watch the simulation in sumo-gui: buildings, petrol stations, shops and the streets that are not simulated."""

import xml.etree.ElementTree as ET
from xml.sax.saxutils import quoteattr

# First match wins: (OpenStreetMap key, values or None for any, colour, layer).
PLACES = [
    ("amenity", {"fuel"}, "230,120,20", 3),
    ("shop", None, "200,60,120", 3),
    ("amenity", {"school", "kindergarten", "college", "university"}, "235,200,60", 2),
    ("amenity", {"hospital", "clinic", "doctors"}, "220,70,70", 2),
    ("amenity", {"parking"}, "185,195,215", 1),
    ("landuse", {"retail", "commercial"}, "235,215,225", 0),
    ("landuse", {"industrial"}, "220,215,205", 0),
    ("building", None, "190,185,180", 2),
]


def write_places(osm_file, town, simulated, out_file):
    """town: the whole map; simulated: the part with traffic. sumo-gui shows the type as label, so it holds the name."""
    nodes, shapes = {}, []

    def add(i, points, color, layer, name="", fill=1):
        shape = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
        shapes.append(f'<poly id="{i}" type={quoteattr(name or ' ')} color="{color}" fill="{fill}" layer="{layer}" lineWidth="2" shape="{shape}"/>')

    for e in town.getEdges():
        if not simulated.hasEdge(e.getID()) and not (e.getID().startswith("-") and town.hasEdge(e.getID()[1:])):
            add(f"street_{e.getID()}", [move(p, town, simulated) for p in e.getShape()], "165,165,165", 1, fill=0)
    for _, e in ET.iterparse(osm_file):
        if e.tag not in ("node", "way"):
            continue
        tags = {t.get("k"): t.get("v") for t in e.findall("tag")}
        found = next(((k, c, layer) for k, values, c, layer in PLACES if k in tags and (values is None or tags[k] in values)), None)
        name = (tags.get("name") or tags.get("brand") or "") if "amenity" in tags or "shop" in tags else ""
        if e.tag == "node":
            x, y = nodes[e.get("id")] = simulated.convertLonLat2XY(float(e.get("lon")), float(e.get("lat")))
            if found and found[0] in ("amenity", "shop"):
                add(f"node_{e.get('id')}", [(x - 5, y - 5), (x + 5, y - 5), (x + 5, y + 5), (x - 5, y + 5)], found[1], found[2], name)
        elif found and "highway" not in tags:
            points = [nodes[n.get("ref")] for n in e.findall("nd") if n.get("ref") in nodes]
            if len(points) > 2:
                add(f"way_{e.get('id')}", points, found[1], found[2], name)
        e.clear()
    out_file.write_text("\n".join(["<additional>", *shapes, "</additional>"]), encoding="utf-8")
    return len(shapes)


def move(point, old, new):
    """Coordinates of one network in another."""
    return new.convertLonLat2XY(*old.convertXY2LonLat(*point))


def write_settings(out_file, x, y):
    """Light background, names of the places, and a view of the point x, y."""
    out_file.write_text(f"""<viewsettings>
  <scheme name="lampion">
    <background backgroundColor="245,245,240"/>
    <polys polyType_show="1" polyType_size="45" polyType_color="black"/>
    <vehicles vehicle_exaggeration="1.5"/>
  </scheme>
  <viewport x="{x:.0f}" y="{y:.0f}" zoom="900"/>
  <delay value="50"/>
</viewsettings>
""", encoding="utf-8")


def write_config(out_file, net_file, cars_file, additional, end, left):
    out_file.write_text(f"""<configuration>
  <input>
    <net-file value="{net_file.name}"/>
    <route-files value="{cars_file.name}"/>
    <additional-files value="{','.join(f.name for f in additional)}"/>
  </input>
  <time><end value="{end}"/></time>
  <processing><time-to-teleport value="300"/><collision.action value="none"/></processing>
  <gui_only><gui-settings-file value="view.xml"/><start value="true"/><window-size value="950,900"/><window-pos value="{left},0"/></gui_only>
</configuration>
""", encoding="utf-8")
