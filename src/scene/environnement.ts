/**
 * Ciel de jour, soleil, lumière ambiante et ombres simples.
 * L'ombre du soleil ne couvre qu'une petite zone autour de la voiture (rapide sur téléphone).
 */
import * as THREE from 'three';

const SKY_TOP = new THREE.Color(0x3d7fd6);
const SKY_HORIZON = new THREE.Color(0xcfe4f5);

export class Environment {
  readonly sun: THREE.DirectionalLight;
  private sunOffset = new THREE.Vector3(-60, 110, -40);

  constructor(scene: THREE.Scene) {
    scene.background = SKY_HORIZON.clone();
    scene.fog = new THREE.Fog(SKY_HORIZON.getHex(), 350, 2300);

    // dôme de ciel en dégradé (un seul objet, sans texture)
    const skyGeo = new THREE.SphereGeometry(3000, 24, 12);
    const colors: number[] = [];
    const p = skyGeo.attributes.position as THREE.BufferAttribute;
    const c = new THREE.Color();
    for (let i = 0; i < p.count; i++) {
      const h = Math.max(0, p.getY(i) / 3000);
      c.copy(SKY_HORIZON).lerp(SKY_TOP, Math.pow(h, 0.55));
      colors.push(c.r, c.g, c.b);
    }
    skyGeo.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
    const sky = new THREE.Mesh(
      skyGeo,
      new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide, fog: false, depthWrite: false }),
    );
    sky.renderOrder = -1;
    sky.frustumCulled = false;
    sky.name = 'sky';
    scene.add(sky);

    // soleil (disque lumineux)
    const sunDisc = new THREE.Mesh(
      new THREE.CircleGeometry(70, 24),
      new THREE.MeshBasicMaterial({ color: 0xfff6d8, fog: false }),
    );
    sunDisc.position.copy(this.sunOffset).normalize().multiplyScalar(2600);
    sunDisc.lookAt(0, 0, 0);
    sky.add(sunDisc);

    scene.add(new THREE.HemisphereLight(0xcfe6ff, 0x4d6b35, 1.25));

    this.sun = new THREE.DirectionalLight(0xfff1dc, 2.4);
    this.sun.castShadow = true;
    const cam = this.sun.shadow.camera;
    cam.left = -14;
    cam.right = 14;
    cam.top = 14;
    cam.bottom = -14;
    cam.near = 10;
    cam.far = 260;
    this.sun.shadow.bias = -0.0005;
    this.sun.shadow.normalBias = 0.03;
    scene.add(this.sun, this.sun.target);
  }

  setQuality(high: boolean): void {
    const size = high ? 1024 : 512;
    if (this.sun.shadow.mapSize.x !== size) {
      this.sun.shadow.mapSize.set(size, size);
      this.sun.shadow.map?.dispose();
      this.sun.shadow.map = null;
    }
  }

  /** l'ombre suit la voiture ; le ciel reste centré sur la caméra */
  follow(x: number, z: number, camera: THREE.Camera, scene: THREE.Scene): void {
    this.sun.position.set(x + this.sunOffset.x, this.sunOffset.y, z + this.sunOffset.z);
    this.sun.target.position.set(x, 0, z);
    const sky = scene.getObjectByName('sky');
    if (sky) sky.position.set(camera.position.x, 0, camera.position.z);
  }
}
