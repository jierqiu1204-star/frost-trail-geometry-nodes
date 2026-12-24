"""Blender 5.3.1 · read-only acceptance checks. Run from a new background process only.
No network or saves. Optionally check a trusted edited copy with -- --answer path.blend.
"""
import bpy as b
import math, hashlib, platform, sys, collections
from pathlib import Path
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
if not b.app.background:
    raise RuntimeError('Run from a separate background Blender process to avoid replacing your open scene.')
if not __debug__:
    raise RuntimeError('Checks require Python assertions to be enabled.')
src=Path(__file__).resolve().with_name('GT_23843.blend')
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
answer=None
if args:
    if len(args)!=2 or args[0]!='--answer':
        raise ValueError('Use -- alone, or -- --answer followed by the path to a trusted local .blend copy.')
    answer=Path(args[1]).resolve(strict=True)
    if not answer.is_file() or answer.suffix.lower()!='.blend' or answer.samefile(src):
        raise ValueError('Choose a separate saved .blend copy.')
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
signature=sha(src)
def note(*parts):print('CHECK',*parts,flush=True)
note('Blender',b.app.version_string,'Python',platform.python_version(),platform.system(),platform.machine())
note('source',src.name,signature)
b.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
scene=b.context.scene
root=next(o for o in scene.objects if o.name.startswith('FOREST'))
mod=root.modifiers[0]
assert mod.type=='NODES' and mod.show_viewport and mod.show_render
tree=mod.node_group
props={it.name.split(' /  ')[-1].strip():getattr(mod.properties.inputs,it.identifier)
       for it in tree.interface.items_tree
       if it.item_type=='SOCKET' and it.in_out=='INPUT' and hasattr(it,'default_value')}
defaults={k:props[k].value for k in props}
assert defaults['Radius']==2 and not defaults['Grid'] and not defaults['Map'] and not defaults['Points']
assert not b.data.libraries
unexpected=[Path(p).name for p in b.utils.blend_paths(absolute=True,packed=False) if p]
assert not unexpected,unexpected
assert not [im for im in b.data.images if im.source=='FILE'and im.filepath and not im.packed_file]
assert not [tx for tx in b.data.texts if tx.use_module]
links=[link for group in b.data.node_groups for link in group.links]
assert all(l.is_valid for l in links)
assert all(len(group.nodes)>2 for group in b.data.node_groups)
note('missing external files = 0; external dependencies = 0; executable text blocks = 0')
note('node groups',len(b.data.node_groups),'nodes',sum(len(g.nodes) for g in b.data.node_groups),'links',len(links),'materials',len(b.data.materials),'cameras',len(b.data.cameras))
note('units',scene.unit_settings.system,scene.unit_settings.scale_length,'engine',scene.render.engine,'device',scene.cycles.device,'threads',scene.render.threads)
assert len(b.data.scenes)==1 and not b.data.actions and not b.data.armatures
assert not [n for g in b.data.node_groups for n in g.nodes if 'SIMULATION' in n.type or 'BAKE' in n.type]
assert not [o for o in scene.objects if o.animation_data and o.animation_data.drivers]
assert defaults['Path'].type=='CURVE' and defaults['Path'].data.splines[0].type=='BEZIER'
assert len(defaults['Sites'].data.vertices)==239
assert len(b.data.materials)>0 and all(
    m.node_tree and any(n.type=='OUTPUT_MATERIAL' and n.is_active_output and n.inputs[0].is_linked
                        for n in m.node_tree.nodes) and all(l.is_valid for l in m.node_tree.links)
    for m in b.data.materials)
sources=[defaults[key] for key in ('01 冷杉','02 白杨','03 赤槭')]
for lib in sources:
    assert all(any(tag in o.name and o.type=='MESH' and len(o.data.polygons)>0 and len(o.data.materials)>0
                   for o in lib.objects) for tag in ('枝干','叶簇'))
note('scenes',len(b.data.scenes),'editable tree species',len(sources),'sites',len(defaults['Sites'].data.vertices),
     'Bezier path, separate trunks and foliage, material outputs: PASS')
note('static scene: Geometry Nodes active, no animation, armature, simulation or baked nodes')
def raw(x):return x() if callable(x)else x
def evaluate(**changes):
    for k,v in defaults.items():
        if props[k].value!=changes.get(k,v):props[k].value=changes.get(k,v)
    assert all(k in props for k in changes)
    root.update_tag()
    b.context.view_layer.update()
    graph=b.context.evaluated_depsgraph_get()
    o=root.evaluated_get(graph)
    gs=o.evaluated_geometry() if hasattr(o,'evaluated_geometry') else b.types.GeometrySet.from_evaluated_object(o)
    assert not len(o.modifiers[0].node_warnings)
    return gs
def read(**changes):
    gs=evaluate(Points=True,**changes)
    mesh=raw(gs.mesh)
    if not mesh or not len(mesh.vertices):return {}
    names=('site','species','trail_m','scale_k','yaw_rad','lot','slope_deg')
    arrays={k:[t.value for t in mesh.attributes[k].data] for k in names if k in mesh.attributes}
    rows={}
    for i,v in enumerate(mesh.vertices):
        d={k:a[i]for k,a in arrays.items()}; uid=d['site']
        assert uid not in rows
        d['xyz']=tuple(v.co);rows[uid]=d
    return rows
def transform_at(pts,i):
    return pts.attributes['instance_transform'].data[i].value.copy()
def same_matrix(a,d):
    return all(math.isclose(a[i][j],d[i][j],abs_tol=1e-5,rel_tol=0) for i in range(4) for j in range(4))
def instances(rows,**changes):
    g=evaluate(**changes)
    pts=raw(g.instances_pointcloud);refs=raw(g.instance_references)
    assert pts and len(pts.points)
    actual={}
    for i,item in enumerate(pts.attributes['site'].data):
        key=item.value;idx=pts.attributes['.reference_index'].data[i].value
        if key==0 and key not in rows:continue  # the one nested understory container
        row=rows[key]
        assert key not in actual
        xyz=tuple(pts.attributes['position'].data[i].vector)
        assert math.dist(xyz,row['xyz'])<.0001
        expected=(Matrix.Translation(row['xyz']) @ Matrix.Rotation(row['yaw_rad'],4,'Z')
                  @ Matrix.Scale(row['scale_k'],4))
        assert same_matrix(transform_at(pts,i),expected),('instance transform',key)
        typ=pts.attributes['species'].data[i].value
        assert typ==row['species'] and 0<=typ<=2
        assert refs[idx].name.startswith(('01','02','03')[typ]),(typ,idx,refs[idx].name)
        actual[key]=typ
    assert set(rows)==set(actual) and len(pts.points)==len(rows)+(0 if changes.get('Grid')or changes.get('Cover')==0 else 1)
    return len(actual)
baseline=read()
assert len(baseline)==107
kinds=collections.Counter(x['species']for x in baseline.values())
assert set(kinds)=={0,1,2}
note('woodland live tree instances',instances(baseline),'Abies',kinds[0],'Populus',kinds[1],'Acer',kinds[2])
# Independently raycast against the editable source terrain, not the output.
# Use Blender’s own tessellation of each nonplanar quad. An alternate diagonal gives another surface.
root.data.calc_loop_triangles()
ground=BVHTree.FromPolygons([v.co[:]for v in root.data.vertices],[p.vertices[:]for p in root.data.loop_triangles],all_triangles=True)
curve=defaults['Path']
def path_segments():
    graph=b.context.evaluated_depsgraph_get()
    q=curve.evaluated_get(graph)
    line=q.to_mesh()
    try:
        pts=[(q.matrix_world @ v.co).to_2d()for v in line.vertices]
        return [(pts[a],pts[d]-pts[a])for a,d in (e.vertices for e in line.edges)]
    finally:q.to_mesh_clear()
def check_path(rows):
    edges=path_segments();assert edges
    delta=0.
    for row in rows.values():
        p=Vector(row['xyz'][:2])
        value=min((p-a-d*max(0,min(1,(p-a).dot(d)/max(d.length_squared,1e-18)))).length for a,d in edges)
        delta=max(delta,abs(value-row['trail_m']))
        assert value>1.9999
    assert delta<.001,delta
    return delta
zerr=0.
for d in baseline.values():
    x,y,z=d['xyz']
    hit=ground.ray_cast((x,y,32),(0,0,-1),90)[0]
    assert hit is not None
    zerr=max(zerr,abs(z-hit.z))
    assert z> -8.16 and d['trail_m']>2.0 and d['slope_deg']<=defaults['Slope']+.0001
assert zerr<.003,zerr
note('root projection max error m',round(zerr,6),'trail distance max error m',round(check_path(baseline),6))
surveys={}
for radius,count in [(2.,88),(0.,110),(1.99,110),(4.,66),(10.,0)]:
    rows=read(Grid=True,Radius=radius)
    expected={(float(x),float(y),0.)for x in range(-10,11,2) for y in range(-10,11,2) if abs(x)>radius}
    assert len(rows)==count and {d['xyz']for d in rows.values()}==expected
    assert all(abs(abs(r['xyz'][0])-r['trail_m'])<.0001 for r in rows.values())
    if count:
        assert instances(rows,Grid=True,Radius=radius)==count
    else:
        empty=raw(evaluate(Grid=True,Radius=radius).instances_pointcloud)
        assert not empty or not len(empty.points)
    surveys[radius]=rows
    note('survey radius m',radius,'roots',count,'removed',121-count)
base_grid=surveys[2.]
wide_grid=surveys[0.]
assert base_grid.keys()<wide_grid.keys()
for key,d in base_grid.items():
    assert d==wide_grid[key],(key,d,wide_grid[key])
assert {wide_grid[k]['xyz'][0] for k in wide_grid.keys()-base_grid.keys()}=={-2.,2.}
note('unchanged retained sites',len(base_grid),'new sites in two columns',len(wide_grid)-len(base_grid))
note('live translation, rotation and scale checked against site data: PASS')
assert read(Grid=True,Fill=0.,Slope=0.,Jitter=1.)==base_grid
for radius in [2.,0.]:
    gs=evaluate(Grid=True,Map=True,Radius=radius)
    pts=raw(gs.instances_pointcloud);refs=raw(gs.instance_references)
    cut=sum(refs[d.value].name.startswith('24')for d in pts.attributes['.reference_index'].data)
    assert len(pts.points)==121 and cut==(33 if radius==2. else 11)
    note('plan marks',len(pts.points),'removed crosses',cut)
bad=read(Grid=True,Scale=.9)
assert len(bad)==88 and len(bad)!=110
note('negative control: scale-only change remains',len(bad),'and fails 110-tree target')
changed=read(Seed=477)
assert changed!=baseline
assert read()==baseline
assert set(read(Slope=18.))<set(baseline)
assert set(read(Fill=.5))<set(baseline) and not read(Fill=0.)
assert set(baseline)<set(read(Fill=1.))
assert all(r['species']==0 for r in read(Mix=0.).values())
assert all(r['species']in (1,2) for r in read(Mix=1.).values())
assert read(Cover=0.)==baseline
land=evaluate()
components=raw(land.instance_references)
count_herbs=sum(len(group.points) for group in [raw(x.instances_pointcloud) for x in components] if group and len(group.points)>1)
note('understory instances',count_herbs)
assert count_herbs>100
dry=evaluate(Cover=0.)
assert all(not raw(a.instances_pointcloud) or len(raw(a.instances_pointcloud).points)<=1 for a in raw(dry.instance_references))

scaled=read(Scale=1.25)
assert set(scaled)==set(baseline) and all(abs(scaled[k]['scale_k']-d['scale_k']*1.25)<.0001 for k,d in baseline.items())
assert instances(scaled,Scale=1.25)==len(baseline)
assert read(Jitter=0.)!=baseline
note('seed change / restore, density, slope, mix, scale, jitter and ground cover isolation: PASS')
offset=curve.location.copy()
try:
    curve.location.x+=3.5
    edited=read()
    assert set(edited)!=set(baseline)
    note('curve translated +3.5 m, valid trees',len(edited),'distance error m',round(check_path(edited),6))
finally:
    curve.location=offset
assert read()==baseline
assert instances(baseline)==len(baseline)
assert sha(src)==signature
note('restored original transforms and species; source hash unchanged: PASS')

def check_answer(path, retained, target):
    """Read the saved output as is. No parameter changes, node-name matching or render."""
    digest=sha(path)
    b.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    scene_now=b.context.scene
    forest=next((o for o in scene_now.objects if o.name.startswith('FOREST')),None)
    assert forest and forest.type=='MESH', 'Keep the FOREST object from the starter project.'
    assert scene_now.unit_settings.system=='METRIC' and scene_now.unit_settings.scale_length==1
    assert any(m.type=='NODES' and m.node_group and m.show_render and m.show_viewport
               for m in forest.modifiers), 'Keep an editable Geometry Nodes modifier active.'
    graph=b.context.evaluated_depsgraph_get()
    obj=forest.evaluated_get(graph)
    assert all(not len(m.node_warnings) for m in obj.modifiers if m.type=='NODES')
    gs=obj.evaluated_geometry() if hasattr(obj,'evaluated_geometry') else b.types.GeometrySet.from_evaluated_object(obj)
    pts=raw(gs.instances_pointcloud)
    refs=raw(gs.instance_references)
    actual=len(pts.points) if pts else 0
    assert actual==len(target), f'Expected {len(target)} tree instances, found {actual}. Show the trees, not the map or vertices.'
    for attr in ('site','species','instance_transform','.reference_index'):
        assert attr in pts.attributes, 'Missing instance attribute: '+attr
    wanted={tuple(r['xyz']) for r in target.values()}
    seen=set()
    for i,item in enumerate(pts.attributes['site'].data):
        uid=item.value
        assert uid not in seen, ('duplicate site',uid)
        seen.add(uid)
        mat=obj.matrix_world @ transform_at(pts,i)
        xy=tuple(round(x) for x in mat.translation)
        assert xy in wanted and math.dist(xy,mat.translation)<=1e-4, ('unexpected root',uid,xy)
        wanted.remove(xy)
        typ=pts.attributes['species'].data[i].value
        idx=pts.attributes['.reference_index'].data[i].value
        assert 0<=typ<=2 and refs[idx].name.startswith(('01','02','03')[typ]), ('wrong tree source',uid)
        assert mat.to_3x3().determinant()>0, ('degenerate instance',uid)
        if uid in retained:
            row=retained[uid]
            assert typ==row['species'], ('retained species changed',uid)
            expected=(Matrix.Translation(row['xyz']) @ Matrix.Rotation(row['yaw_rad'],4,'Z')
                      @ Matrix.Scale(row['scale_k'],4))
            assert same_matrix(mat,expected), ('retained transform changed',uid)
    assert not wanted and set(retained)<=seen, 'The prior site IDs must be retained.'
    assert sha(path)==digest and sha(src)==signature
    note('saved answer: roots',len(seen),'unchanged',len(retained),'added',len(seen)-len(retained),'PASS')

if answer is not None:
    check_answer(answer,base_grid,wide_grid)
