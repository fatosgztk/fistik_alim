/* 3D fıstık sahnesi (three.js). Mouse ile üzerine gelinen fıstık dengeli oranda büyür. */
(function () {
  const RENK = { kabuk: 0xDCC7A1, kabukIc: 0xB89A70, ic: 0x8FB651, icKoyu: 0x6E9A3A, zar: 0x7E4E5C };

  function fistikYap() {
    const g = new THREE.Group();
    // Kabuk: bir kenarı açık (çıtlak) elipsoit
    const aciklik = 0.55 + Math.random() * 0.35;
    const kabukGeo = new THREE.SphereGeometry(1, 48, 32, aciklik / 2, Math.PI * 2 - aciklik);
    const ton = new THREE.Color(RENK.kabuk).offsetHSL((Math.random() - .5) * .02, (Math.random() - .5) * .08, (Math.random() - .5) * .06);
    const dis = new THREE.Mesh(kabukGeo, new THREE.MeshStandardMaterial({ color: ton, roughness: .72, metalness: 0 }));
    const ic = new THREE.Mesh(kabukGeo, new THREE.MeshStandardMaterial({ color: RENK.kabukIc, roughness: .8, side: THREE.BackSide }));
    [dis, ic].forEach(m => { m.scale.set(.74, 1.22, .82); g.add(m); });
    // İç: yeşil fıstık içi ve mor zar lekeleri
    const ici = new THREE.Mesh(new THREE.SphereGeometry(1, 40, 28),
      new THREE.MeshStandardMaterial({ color: RENK.ic, roughness: .45, emissive: 0x1d2a0c, emissiveIntensity: .15 }));
    ici.scale.set(.6, 1.06, .66);
    g.add(ici);
    const zar = new THREE.Mesh(new THREE.SphereGeometry(1.01, 32, 20, Math.PI * .6, Math.PI * .9, .2, 1.3),
      new THREE.MeshStandardMaterial({ color: RENK.zar, roughness: .6 }));
    zar.scale.copy(ici.scale);
    g.add(zar);
    // Uç (küçük sivri)
    const uc = new THREE.Mesh(new THREE.SphereGeometry(.13, 16, 12), dis.material);
    uc.scale.set(1, 1.7, 1);
    uc.position.y = 1.2;
    g.add(uc);
    return g;
  }

  function FistikSahnesi(canvas, s) {
    s = Object.assign({ adet: 16, alan: [16, 9, 6], kamera: 13, buyume: 1.32, tek: false, sabit: false }, s || {});
    const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(40, 1, .1, 100);
    camera.position.set(0, 0, s.kamera);
    scene.add(new THREE.HemisphereLight(0xFFF4DE, 0x7A5C40, .72));
    const gunes = new THREE.DirectionalLight(0xFFE9C4, .7); gunes.position.set(5, 8, 7); scene.add(gunes);
    const dolgu = new THREE.DirectionalLight(0xC9DFA4, .35); dolgu.position.set(-6, -3, 4); scene.add(dolgu);

    const fistiklar = [];
    for (let i = 0; i < s.adet; i++) {
      const f = fistikYap();
      const temel = s.tek ? 1.6 : .55 + Math.random() * .55;
      f.userData = {
        temel, hedef: temel, faz: Math.random() * 6.28, hiz: .2 + Math.random() * .35,
        donus: new THREE.Vector3((Math.random() - .5) * .006, (Math.random() - .5) * .01, (Math.random() - .5) * .004),
        y0: 0
      };
      if (!s.tek) f.position.set((Math.random() - .5) * s.alan[0], (Math.random() - .5) * s.alan[1], (Math.random() - .5) * s.alan[2]);
      // sabit: logodaki fıstık dönmez; ağzı açık yüzü görünecek bir açıda durur (fareyle üzerine gelince yine büyür)
      if (s.sabit) f.rotation.set(...(s.aci || [0, 0, 0]));
      else f.rotation.set(Math.random() * 6, Math.random() * 6, Math.random() * 6);
      f.userData.y0 = f.position.y;
      f.scale.setScalar(temel);
      scene.add(f); fistiklar.push(f);
    }

    const ray = new THREE.Raycaster(), fare = new THREE.Vector2(-9, -9);
    let uzerinde = null, paralaksX = 0, paralaksY = 0;
    function fareGuncelle(x, y) {
      const r = canvas.getBoundingClientRect();
      fare.x = ((x - r.left) / r.width) * 2 - 1;
      fare.y = -((y - r.top) / r.height) * 2 + 1;
      paralaksX = fare.x; paralaksY = fare.y;
    }
    window.addEventListener('pointermove', e => fareGuncelle(e.clientX, e.clientY));
    canvas.addEventListener('pointerleave', () => fare.set(-9, -9));

    function boyut() {
      const w = canvas.clientWidth, h = canvas.clientHeight;
      if (canvas.width !== Math.floor(w * renderer.getPixelRatio()) || canvas.height !== Math.floor(h * renderer.getPixelRatio())) {
        renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix();
      }
    }
    const saat = new THREE.Clock();
    function ciz() {
      boyut();
      const t = saat.getElapsedTime();
      ray.setFromCamera(fare, camera);
      const vurus = ray.intersectObjects(fistiklar, true)[0];
      let yeni = null;
      if (vurus) { yeni = vurus.object; while (yeni.parent && !fistiklar.includes(yeni)) yeni = yeni.parent; }
      if (yeni !== uzerinde) { uzerinde = yeni; canvas.style.cursor = yeni ? 'pointer' : ''; }
      for (const f of fistiklar) {
        const u = f.userData;
        u.hedef = f === uzerinde ? u.temel * s.buyume : u.temel;
        const olcek = f.scale.x + (u.hedef - f.scale.x) * .12;  // yumuşak büyüme
        f.scale.setScalar(olcek);
        const hiz = f === uzerinde ? 3 : 1;
        if (!s.sabit) { f.rotation.x += u.donus.x * hiz; f.rotation.y += u.donus.y * hiz + (s.tek ? .008 : 0); f.rotation.z += u.donus.z * hiz; }
        if (!s.tek) f.position.y = u.y0 + Math.sin(t * u.hiz + u.faz) * .35;
      }
      if (!s.sabit) camera.position.x += (paralaksX * .8 - camera.position.x) * .04;
      if (!s.sabit) camera.position.y += (paralaksY * .5 - camera.position.y) * .04;
      camera.lookAt(0, 0, 0);
      renderer.render(scene, camera);
      requestAnimationFrame(ciz);
    }
    ciz();
  }
  window.FistikSahnesi = FistikSahnesi;
})();
