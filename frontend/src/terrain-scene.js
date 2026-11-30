import {
  AmbientLight, BoxGeometry, Color, DirectionalLight, Group, InstancedMesh,
  Mesh, MeshBasicMaterial, MeshStandardMaterial, Object3D, OrthographicCamera,
  Scene, Vector3, WebGLRenderer, MathUtils
} from "three";

const SIZE = 30;
const point = index => new Vector3(index % SIZE - (SIZE - 1) / 2, 0, Math.floor(index / SIZE) - (SIZE - 1) / 2);

export function makeTerrain(host, grid, path, onContextLost) {
  if (grid.length !== SIZE * SIZE || path.length < 2) return null;
  let renderer;
  try {
    renderer = new WebGLRenderer({ alpha:true, antialias:true, powerPreference:"low-power" });
  } catch {
    return null;
  }
  const scene = new Scene();
  const board = new Group();
  scene.add(board);
  scene.add(new AmbientLight(0xb9d8f4, 1.6));
  const key = new DirectionalLight(0xe3f0ff, 2.5);
  key.position.set(-18, 40, 32);
  scene.add(key);
  const fill = new DirectionalLight(0x527cb7, 1.8);
  fill.position.set(28, 10, -22);
  scene.add(fill);
  const base = new Mesh(new BoxGeometry(31.4, 1.08, 31.4), new MeshStandardMaterial({color:0x172534, roughness:.75}));
  base.position.y = -.73;
  board.add(base);

  const tileShape = new BoxGeometry(.92, 1, .92);
  const tiles = new InstancedMesh(tileShape, new MeshStandardMaterial({ roughness:.88 }), grid.length);
  const dummy = new Object3D();
  const dark = new Color(0x111d2a);
  const darkAlt = new Color(0x172735);
  const wall = new Color(0x394f67);
  for (let index = 0; index < grid.length; index++) {
    const blocked = grid[index] === "#";
    const height = blocked ? .6 + (index * 17 % 11) / 42 : .065;
    dummy.position.copy(point(index));
    dummy.position.y = height / 2 - .14;
    dummy.scale.set(1, height, 1);
    dummy.updateMatrix();
    tiles.setMatrixAt(index, dummy.matrix);
    tiles.setColorAt(index, blocked ? wall : index % 3 === 0 ? darkAlt : dark);
  }
  board.add(tiles);

  // One instance per observed step. The draw count reveals the prefix on scroll.
  const paths = new InstancedMesh(new BoxGeometry(1, .09, .22), new MeshBasicMaterial({color:0xd5fa62}), path.length-1);
  for (let i = 1; i < path.length; i++) {
    const start = point(path[i-1]), end = point(path[i]);
    dummy.position.copy(start).lerp(end, .5);
    dummy.position.y = .02;
    dummy.scale.set(start.distanceTo(end) + .23, 1, 1);
    dummy.rotation.y = start.x === end.x ? Math.PI / 2 : 0;
    dummy.updateMatrix();
    paths.setMatrixAt(i-1, dummy.matrix);
  }
  board.add(paths);
  const ends = new BoxGeometry(.61,.23,.61);
  for (const [ix, color] of [[path[0], 0x90e5ff], [path.at(-1), 0xf7f6df]]) {
    const marker = new Mesh(ends,new MeshBasicMaterial({color}));
    marker.position.copy(point(ix));
    marker.position.y = .067;
    board.add(marker);
  }

  const camera = new OrthographicCamera(-24,24,24,-24,.1,180);
  const canvas = renderer.domElement;
  canvas.setAttribute("aria-hidden","true");
  canvas.addEventListener("webglcontextlost",onContextLost);
  host.append(canvas);
  let progress = 0;
  let viewWidth = 1;
  let viewHeight = 1;
  const aim = new Vector3();
  function paint(value) {
    progress = MathUtils.clamp(value, 0, 1);
    const easing = MathUtils.smoothstep(progress, 0, 1);
    const theta = MathUtils.lerp(.76, -.30, easing);
    const radius = MathUtils.lerp(38, 28, easing);
    camera.position.set(Math.sin(theta)*radius, MathUtils.lerp(30,55,easing), Math.cos(theta)*radius);
    camera.lookAt(aim);
    camera.zoom = MathUtils.lerp(1.02,1.20,easing);
    camera.updateProjectionMatrix();
    paths.count = Math.max(4, Math.floor((paths.instanceMatrix.count) * (.18 + .82*progress)));
    renderer.render(scene,camera);
  }
  function resize() {
    viewWidth = Math.max(host.clientWidth,1);
    viewHeight = Math.max(host.clientHeight,1);
    const span = 21 * Math.max(1,viewHeight/viewWidth);
    const aspect = viewWidth/viewHeight;
    camera.top = span; camera.bottom = -span;
    camera.left = -span*aspect; camera.right = span*aspect;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.6));
    renderer.setSize(viewWidth,viewHeight,false);
    paint(progress);
  }
  const resizeObserver = new ResizeObserver(resize);
  resizeObserver.observe(host);
  resize();
  return {
    paint,
    dispose() {
      resizeObserver.disconnect();
      const geometry = new Set(), materials = new Set();
      scene.traverse(object=>{
        if (object.geometry) geometry.add(object.geometry);
        if (object.material) materials.add(object.material);
        if (object.isInstancedMesh) object.dispose();
      });
      geometry.forEach(item=>item.dispose());
      materials.forEach(item=>item.dispose());
      renderer.dispose();
      canvas.removeEventListener("webglcontextlost",onContextLost);
      canvas.remove();
    }
  };
}
