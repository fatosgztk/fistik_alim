/* Rol bazlı iş ekranları. Her ekran yalnızca Arayüz Sözleşmesi'ndeki uç noktaları kullanır. */
const ROL_ADI = { kantarci: 'Kantarcı', kalite_kontrolcu: 'Kalite kontrolcü', muhasebe: 'Muhasebe', yonetici: 'Yönetici', uretici: 'Üretici' };
const DURUM = { TARTILDI: ['Tartıldı', ''], SINIFLANDIRILDI: ['Sınıflandırıldı', 'yesil'], KABUL_EDILDI: ['Kabul edildi', 'yesil'], ODENDI: ['Ödendi', 'mor'], IPTAL: ['İptal', 'kirmizi'] };
const R_DURUM = { ALINDI: ['Bekleniyor', ''], GELDI: ['Geldi', 'yesil'], GELMEDI: ['Gelmedi', 'kirmizi'], IPTAL: ['İptal', 'kirmizi'] };
const TUR = { kuru: 'Kuru', yas: 'Yaş' };
const STOK_NEDEN = { kabul: 'Kabul', duzeltme: 'Düzeltme', satis: 'Satış', fire: 'Fire', kuruma: 'Kuruma', komisyoncu_satisi: 'Komisyoncu satışı', satis_iptal: 'Satış iptali' };
const GUNLER = ['pazartesi', 'sali', 'carsamba', 'persembe', 'cuma', 'cumartesi', 'pazar'];
const GUN_ADI = ['Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi', 'Pazar'];
let BEN = null, ZAMANLAYICI = null;
const $ = (s, k = document) => k.querySelector(s);
const $$ = (s, k = document) => [...k.querySelectorAll(s)];

function ciz(html) { const m = $('#icerik'); m.innerHTML = html; m.style.animation = 'none'; void m.offsetHeight; m.style.animation = ''; return m; }
function etiket(d, tablo = DURUM) { const [y, c] = tablo[d] || [d, '']; return `<span class="etiket ${c}">${esc(y)}</span>`; }
function sinifYaz(s) { return s == null ? '—' : s === 'ISKARTA' ? 'Iskarta' : s + '. sınıf'; }
async function guvenli(is, basari) { try { const r = await is(); if (basari) bildir(basari); return r; } catch (h) { bildir(h.message, true); return undefined; } }
function yenileHer(sn, fn) { clearInterval(ZAMANLAYICI); ZAMANLAYICI = setInterval(fn, sn * 1000); }

/* ---------- ortak parçalar ---------- */
function ureticiAra(kap, secince, yer = 'TC, üretici no ya da ad ile ara', listele = false) {
  kap.innerHTML = `<input placeholder="${yer}"><div class="sonuclar"></div>`;
  const inp = $('input', kap), son = $('.sonuclar', kap); let z;
  inp.oninput = () => {
    clearTimeout(z);
    z = setTimeout(async () => {
      const q = inp.value.trim();
      if (q.length < 2 && !listele) { son.innerHTML = ''; return; }
      // listele: kutu boşken kayıtlı üreticilerin ilk 20'si gösterilir (yalnızca yöneticinin Üreticiler ekranı)
      const l = await guvenli(() => api('GET', '/ureticiler' + (q.length < 2 ? '' : '?ara=' + encodeURIComponent(q)))) || [];
      son.innerHTML = l.length ? l.map((u, i) => `<div class="liste-ogesi" data-i="${i}"><div><b>${esc(u.ad_soyad)}</b><div class="soluk">${esc(u.uretici_no)}${u.tc_kimlik_no ? ' · ' + esc(u.tc_kimlik_no) : ''}</div></div>${u.aktif ? '' : '<span class="etiket kirmizi">Pasif</span>'}</div>`).join('') : '<div class="bos">Sonuç yok.</div>';
      $$('.liste-ogesi', son).forEach(el => el.onclick = () => { $$('.liste-ogesi', son).forEach(x => x.classList.remove('secili')); el.classList.add('secili'); secince(l[+el.dataset.i]); });
    }, 250);
  };
  if (listele) inp.oninput();
  inp.focus();
}
async function ureticiNoCoz(no) {
  const l = await api('GET', '/ureticiler?ara=' + encodeURIComponent(no));
  const u = l.find(x => x.uretici_no.toLowerCase() === no.toLowerCase());
  if (!u) throw new Error('Bu üretici numarası bulunamadı.');
  return u.id;
}
function hesapOzeti(h) {
  if (!h) return '';
  return `<div class="soluk" style="margin-top:8px">Birim fiyat ${tl(h.birim_fiyat)} · Tutar ${tl(h.teslimat_tutari)} · Kesinti ${tl(h.kesinti_toplami)}${Number(h.mahsup) ? ' · Borç mahsubu ' + tl(h.mahsup) : ''}</div>
    <div class="satir ara" style="margin-top:6px"><span>Ödenecek</span><b style="font-size:1.25rem;color:var(--fistik-koyu)">${tl(h.odenecek)}</b></div>`;
}
function teslimatKart(t, butonlar = '') {
  return `<div class="kart" data-id="${t.id}"><div class="satir ara"><h3>#${t.id} · ${esc(t.uretici.ad_soyad)}</h3>${etiket(t.durum)}</div>
    <div class="soluk">${esc(t.uretici.uretici_no || '')} · ${TUR[t.tur]} · ${saatYaz(t.tartim_ani)}${t.getiren_kendisi ? '' : ' · Getiren: ' + esc(t.getiren_ad)}</div>
    <div class="satir ara" style="margin-top:10px"><span class="net-goster" style="font-size:1.7rem">${kg(t.net_kg)}</span><span class="etiket ${t.sinif === 'ISKARTA' ? 'kirmizi' : t.sinif ? 'yesil' : ''}">${sinifYaz(t.sinif)}</span></div>
    ${t.elle_girildi ? '<div class="etiket" style="margin-top:8px">✋ Tartım elle girildi</div>' : ''}
    ${t.olcum_elle ? '<div class="etiket" style="margin-top:8px">✋ Ölçüm elle girildi</div>' : ''}
    ${t.itiraz_acik ? '<div class="etiket mor" style="margin-top:8px">İtiraz edildi · yeni ölçüm bekleniyor</div>' : ''}
    ${t.iptal_nedeni ? `<div class="soluk">İptal nedeni: ${esc(t.iptal_nedeni)}</div>` : ''}
    ${hesapOzeti(t.hesap)}<div class="satir" style="margin-top:12px">${butonlar}</div></div>`;
}
async function duzeltmeTalebi(t, alanlar) {
  const bekle = pencere(`#${t.id} için düzeltme talebi`, [
    { ad: 'alan', etiket: 'Ne düzeltilecek?', tip: 'secim', secenekler: alanlar },
    { ad: 'yeni', etiket: 'Doğru değer (brüt/dara için kg: 52,5 · fiyat için TL: 187,35 · üretici için numara: U-00042)' },
    { ad: 'neden', etiket: 'Neden' }], 'Talebi gönder');
  // Doğru değer kutusu seçilen alana göre maskelenir: ağırlık 1 ondalık, fiyat 2 ondalık, üretici numarası metin.
  const form = $$('.perde form').pop(), secim = form.elements.alan, yeniKutu = form.elements.yeni;
  const maskele = () => sayiKutusu(yeniKutu, secim.value === 'uretici_id' ? null : secim.value === 'birim_fiyat' ? 2 : 1);
  secim.onchange = () => { yeniKutu.value = ''; maskele(); }; maskele();
  const v = await bekle;
  if (!v) return;
  await guvenli(async () => {
    let yeni = (v.yeni || '').trim();
    if (v.alan === 'uretici_id') yeni = await ureticiNoCoz(yeni);
    else {  // sayı alanları: Türkçe virgül sunucuya nokta olarak gider (52,5 → 52.5)
      if (yeni.includes(',')) yeni = yeni.replace(/\./g, '').replace(',', '.');  // 1.050,5 → 1050.5; 52.5 olduğu gibi kalır
      if (!/^\d+(\.\d+)?$/.test(yeni)) throw new Error(v.alan === 'birim_fiyat' ? 'Doğru fiyatı sayı olarak yazın (ör. 187,35).' : 'Doğru ağırlığı sayı olarak yazın (ör. 52,5).');
    }
    return api('POST', `/teslimatlar/${t.id}/duzeltme-talebi`, { alan: v.alan, yeni_deger: yeni, neden: v.neden });
  }, 'Talep yöneticiye gönderildi.');
}
function ekstreHtml(e) {
  const AD = { AVANS: 'Avans', TESLIMAT: 'Teslimat', MAHSUP: 'Borç mahsubu', KESINTI_ASIMI: 'Kesinti aşımı', ODEME: 'Ödeme', ODEME_IPTAL: 'Ödeme iptali', FARK: 'Fark kaydı' };
  return `<div class="satir ara"><h3>${esc(e.uretici.ad_soyad)} <span class="soluk">${esc(e.uretici.uretici_no)}</span></h3>
    <div style="text-align:right"><div class="soluk">Borç bakiyesi</div><div class="buyuk-sayi">${tl(e.borc_bakiyesi)}</div></div></div>
    <div class="tablo-kap"><table><tr><th>Tarih</th><th>Hareket</th><th>Tutar</th><th>Açıklama</th></tr>
    ${e.hareketler.slice().reverse().map(h => `<tr><td>${saatYaz(h.zaman)}</td><td>${AD[h.tur] || h.tur}</td><td>${tl(h.tutar)}</td><td class="soluk">${esc(h.aciklama)}</td></tr>`).join('') || '<tr><td colspan="4" class="bos">Hareket yok.</td></tr>'}</table></div>`;
}
async function dilimSecici(kap, tarih, secince) {
  const g = await guvenli(() => api('GET', '/mesai/istisna/' + tarih));  // o günün geçerli saatleri: tek gün istisnası, yoksa haftalık
  if (!g || g.kapali) { kap.innerHTML = '<div class="bos">Bu gün mal kabulü yok.</div>'; return; }
  const [ah, am] = g.acilis.split(':').map(Number), [kh, km] = g.kapanis.split(':').map(Number);
  const dilimler = [];
  // Dilimler saat başı ve buçukta başlar (sunucu kuralı); açılış 08:05 ise ilk dilim 08:30. Bugün için başlamış dilimler gösterilmez.
  const s = new Date(), bugun = `${s.getFullYear()}-${String(s.getMonth() + 1).padStart(2, '0')}-${String(s.getDate()).padStart(2, '0')}`;
  let ilk = Math.ceil((ah * 60 + am) / 30) * 30;
  if (tarih === bugun) ilk = Math.max(ilk, Math.floor((s.getHours() * 60 + s.getMinutes()) / 30) * 30 + 30);
  for (let d = ilk; d + 30 <= kh * 60 + km; d += 30) dilimler.push(`${String(Math.floor(d / 60)).padStart(2, '0')}:${String(d % 60).padStart(2, '0')}`);
  if (!dilimler.length) { kap.innerHTML = '<div class="bos">Bu gün için alınabilecek dilim kalmadı.</div>'; return; }
  kap.innerHTML = `<div class="dilimler">${dilimler.map(s => `<button data-s="${s}">${s}</button>`).join('')}</div>`;
  $$('button', kap).forEach(b => b.onclick = () => secince(`${tarih}T${b.dataset.s}:00+03:00`, b.dataset.s));
}

/* =================== KANTARCI =================== */
async function ekranYeniTeslimat() {
  let secili = null, tur = 'kuru';
  ciz(`<h2>Yeni teslimat</h2><div class="iki">
    <div class="kart"><h3>1 · Üretici</h3><div id="ara"></div>
      <div class="satir" style="margin-top:10px"><button class="btn ikincil kucuk" id="yeniUretici">+ Yeni üretici kaydı</button></div>
      <div id="secili" style="margin-top:12px"></div>
      <h3 style="margin-top:20px">2 · Tartım</h3>
      <div class="secim"><button data-t="kuru" class="secili">🌰 Kuru</button><button data-t="yas">🌿 Yaş</button></div>
      <div id="kaynakBilgi" class="soluk" style="margin-top:8px"></div>
      <div class="satir" style="gap:14px;flex-wrap:nowrap"><div style="flex:1"><label>Brüt (kg) <span id="brutDurum"></span></label><input class="buyuk" id="brut" inputmode="decimal" data-ondalik="1" placeholder="0,0"><button class="btn ikincil kucuk kantar-oku" data-o="brut" style="margin-top:8px;width:100%">⚖️ Kantardan oku</button></div>
      <div style="flex:1"><label>Dara (kg) <span id="daraDurum"></span></label><input class="buyuk" id="dara" inputmode="decimal" data-ondalik="1" placeholder="0,0"><button class="btn ikincil kucuk kantar-oku" data-o="dara" style="margin-top:8px;width:100%">⚖️ Kantardan oku</button></div></div>
      <div class="satir ara" style="margin-top:14px"><span class="soluk">Net</span><span class="net-goster" id="net">0,0 kg</span></div>
      <label><input type="checkbox" id="kendisi" checked style="width:auto"> Ürünü üreticinin kendisi getirdi</label>
      <input id="getiren" class="gizli" placeholder="Getiren kişinin adı">
      <button class="btn tam" id="kaydet">⚖️ Tartımı kaydet</button></div>
    <div><div class="kart"><h3>Şu anki randevular</h3><div id="randevular" class="soluk">Yükleniyor…</div></div>
      <div class="kart" style="margin-top:18px"><h3>Günün fiyatları</h3><div id="fiyatlar"></div></div></div></div>`);
  const sec = u => { secili = u; $('#secili').innerHTML = `<div class="liste-ogesi secili"><b>${esc(u.ad_soyad)}</b><span class="soluk">${esc(u.uretici_no)}</span>${u.aktif ? '' : '<span class="etiket kirmizi">Pasif</span>'}</div>`; $('#brut').focus(); };
  ureticiAra($('#ara'), sec);
  $$('.secim button').forEach(b => b.onclick = () => { tur = b.dataset.t; $$('.secim button').forEach(x => x.classList.toggle('secili', x === b)); });
  const netHesap = () => {
    const b = parseFloat(($('#brut').value || '0').replace(',', '.')), d = parseFloat(($('#dara').value || '0').replace(',', '.')); const n = $('#net');
    const hatali = d > 0 && d >= b;  // dara brütten küçük olmalı; 0,0 göstermek yerine uyar
    n.textContent = hatali ? 'Dara brütten büyük olamaz' : kg(Math.max(b - d, 0));
    n.classList.toggle('uyari', hatali);
    n.classList.remove('zipla'); void n.offsetWidth; n.classList.add('zipla');
  };
  const okuma = { brut: null, dara: null };
  let kantarAcik = false;
  const kipiAyarla = acik => {
    kantarAcik = acik;
    $('#brut').readOnly = acik;
    $$('.kantar-oku').forEach(b => b.classList.toggle('gizli', !acik));
    $('#kaynakBilgi').innerHTML = acik ? '⚖️ Brüt ağırlık kantardan okunur; dara kantardan okunabilir ya da elle yazılabilir.' : '✋ Elle giriş: bu tartım kayıtta “elle girildi” olarak işaretlenir.';
  };
  const durumYaz = (o, html) => $('#' + o + 'Durum').innerHTML = html;
  ['brut', 'dara'].forEach(o => $('#' + o).oninput = () => { okuma[o] = null; durumYaz(o, '<span class="etiket">✋ elle</span>'); netHesap(); });
  // Kantar aynı anda tek tartım yapar (KK-97): bir okuma sürerken iki "Kantardan oku" butonu da kilitlenir.
  const butonlarKilit = k => $$('.kantar-oku').forEach(x => x.disabled = k);
  $$('.kantar-oku').forEach(b => b.onclick = async () => {
    const o = b.dataset.o, inp = $('#' + o);
    butonlarKilit(true); okuma[o] = null; durumYaz(o, '<span class="etiket">okunuyor…</span>');
    try {
      await api('POST', '/kantar/basla', { olcum: o });
      for (let i = 0; i < 40; i++) {
        const a = await api('GET', '/kantar/anlik');
        inp.value = a.deger.replace('.', ','); netHesap();
        if (a.sabit) break;
        await new Promise(r => setTimeout(r, 250));
      }
      const r = await api('POST', '/kantar/oku', { olcum: o });
      okuma[o] = r.okuma_id; inp.value = r.deger.replace('.', ','); netHesap();
      durumYaz(o, '<span class="etiket yesil">🔒 sabitlendi</span>');
    } catch (h) {
      durumYaz(o, '');
      if (h.kod === 'KANTAR_YOK') { kipiAyarla(false); bildir('Kantara bağlanılamadı; ağırlığı elle girebilirsiniz.', true); }
      else bildir(h.message, true);
    } finally { butonlarKilit(false); }
  });
  // Sayfa açılırken kantara bakılır: kantar kapalıysa elle giriş baştan açık gelir (B-10).
  const kantarVarMi = async () => { try { await api('GET', '/kantar/anlik'); return true; } catch (h) { return h.kod !== 'KANTAR_YOK'; } };
  const kantarKipi = async () => !!ta && ta.kaynak === 'simulator' && await kantarVarMi();
  const ta = await guvenli(() => api('GET', '/tartim-ayari'));
  kipiAyarla(await kantarKipi());
  $('#kendisi').onchange = e => $('#getiren').classList.toggle('gizli', e.target.checked);
  $('#yeniUretici').onclick = async () => {
    const v = await pencere('Yeni üretici kaydı', [{ ad: 'ad_soyad', etiket: 'Ad soyad' }, { ad: 'tc', etiket: 'TC kimlik no', rakam: 11, yer: '11 haneli', desen: '[0-9]{11}', desenMesaj: 'TC kimlik no 11 haneli olmalı.' }, { ad: 'telefon', etiket: 'Telefon', rakam: 11, yer: '05XXXXXXXXX', desen: '05[0-9]{9}', desenMesaj: 'Telefon 05 ile başlayan 11 haneli olmalı.' },
    { ad: 'koy', etiket: 'Köy / adres (isteğe bağlı)', zorunlu: false }, { ad: 'kvkk', etiket: 'Üreticiye KVKK aydınlatma metni anlatıldı', tip: 'onay' }]);
    if (!v) return;
    const u = await guvenli(() => api('POST', '/ureticiler', { ad_soyad: v.ad_soyad, tc_kimlik_no: v.tc, telefon: v.telefon, koy_adres: v.koy, kvkk_aydinlatma: v.kvkk === 'evet' }), 'Üretici kaydedildi.');
    if (u) sec(u);
  };
  $('#kaydet').onclick = async () => {
    if (!secili) return bildir('Önce üreticiyi seçin.', true);
    const n = s => (s || '').replace(',', '.').trim();
    const govde = { uretici_id: secili.id, tur, getiren_kendisi: $('#kendisi').checked, getiren_ad: $('#getiren').value };
    ['brut', 'dara'].forEach(o => { if (okuma[o]) govde[o + '_okuma_id'] = okuma[o]; else govde[o + '_kg'] = n($('#' + o).value); });
    const t = await guvenli(() => api('POST', '/teslimatlar', govde), 'Tartım kaydedildi; kalite kontrolüne gönderildi.');
    if (t) { $('#brut').value = $('#dara').value = ''; okuma.brut = okuma.dara = null; durumYaz('brut', ''); durumYaz('dara', ''); netHesap(); }
    else {
      // Kayıt reddedildiyse kantar o arada açılmış ya da kapanmış olabilir; ekran kantarın şu anki durumuna geçer.
      const acik = await kantarKipi(); if (acik !== kantarAcik) kipiAyarla(acik);
      if (kantarAcik && !okuma.brut) bildir('Brüt ağırlığı kantardan okuyun.', true);
    }
  };
  const bugun = bugunTR();
  const [r, f] = await Promise.all([guvenli(() => api('GET', '/randevular?tarih=' + bugun)), guvenli(() => api('GET', '/fiyatlar/bugun'))]);
  const simdi = Date.now();
  const rs = (r || []).filter(x => x.durum === 'ALINDI');
  const adlar = await Promise.all(rs.map(x => api('GET', '/ureticiler/' + x.uretici_id).catch(() => null)));
  $('#randevular').innerHTML = rs.length ? rs.map((x, i) => { const su = new Date(x.baslangic) <= simdi && simdi < new Date(x.bitis); return `<div class="liste-ogesi ${su ? 'secili' : ''}" data-i="${i}"><b>${x.baslangic.slice(11, 16)}</b> ${esc(adlar[i] ? adlar[i].ad_soyad : '')}${su ? ' <span class="etiket yesil">Şimdi</span>' : ''}</div>`; }).join('') : 'Bugün bekleyen randevu yok.';
  $$('#randevular .liste-ogesi').forEach(el => el.onclick = () => adlar[+el.dataset.i] && sec(adlar[+el.dataset.i]));
  $('#fiyatlar').innerHTML = fiyatTablosu(f);
}
function fiyatTablosu(f) {
  if (!f) return '';
  return `<table><tr><th></th><th>1. sınıf</th><th>2. sınıf</th><th>3. sınıf</th></tr>${['kuru', 'yas'].map(t => `<tr><td><b>${TUR[t]}</b></td>${['1', '2', '3'].map(s => `<td>${f[t][s] ? tl(f[t][s].fiyat) : '<span class="etiket kirmizi">Girilmedi</span>'}</td>`).join('')}</tr>`).join('')}</table>`;
}
async function ekranBekleyen() {
  ciz(`<div class="satir ara"><h2>Bekleyen teslimatlar</h2><button class="btn ikincil kucuk" id="yenile">↻ Yenile</button></div><div class="izgara" id="liste"></div>`);
  const yukle = async () => {
    const l = await guvenli(() => api('GET', '/teslimatlar?durum=TARTILDI,SINIFLANDIRILDI')) || [];
    $('#liste').innerHTML = l.length ? l.map(t => {
      const b = [];
      if (t.durum === 'SINIFLANDIRILDI' && t.sinif !== 'ISKARTA' && !t.itiraz_acik) b.push(`<button class="btn kucuk" data-a="kabul">✓ Üretici kabul etti</button>`);
      if (t.durum === 'SINIFLANDIRILDI' && !t.itiraz_yapildi) b.push(`<button class="btn ikincil kucuk" data-a="itiraz">İtiraz</button>`);
      b.push(`<button class="btn ikincil kucuk" data-a="duzelt">Düzeltme</button><button class="btn tehlike kucuk" data-a="iptal">İptal</button>`);
      return teslimatKart(t, b.join(''));
    }).join('') : '<div class="bos">Bekleyen teslimat yok. 🌰</div>';
    $$('#liste .kart').forEach(k => $$('button', k).forEach(b => b.onclick = async () => {
      const t = l.find(x => x.id == k.dataset.id), a = b.dataset.a;
      if (a === 'kabul') await guvenli(() => api('POST', `/teslimatlar/${t.id}/kabul`), 'Teslimat kabul edildi; stoğa eklendi.');
      if (a === 'itiraz') await guvenli(() => api('POST', `/teslimatlar/${t.id}/itiraz`), 'İtiraz işlendi; yeni ölçüm bekleniyor.');
      if (a === 'iptal') { const v = await pencere('Teslimatı iptal et', [{ ad: 'neden', etiket: 'İptal nedeni' }], 'İptal et'); if (v) await guvenli(() => api('POST', `/teslimatlar/${t.id}/iptal`, v), 'Teslimat iptal edildi.'); }
      if (a === 'duzelt') await duzeltmeTalebi(t, [['brut_kg', 'Brüt'], ['dara_kg', 'Dara'], ['uretici_id', 'Üretici']]);
      yukle();
    }));
  };
  $('#yenile').onclick = yukle; await yukle(); yenileHer(15, yukle);
}
async function ekranKesinDuzeltme(alanlar = [['brut_kg', 'Brüt'], ['dara_kg', 'Dara'], ['uretici_id', 'Üretici']], baslik = 'Kabul edilmiş teslimatlarda düzeltme') {
  ciz(`<h2>${baslik}</h2><p class="soluk">Kabul edilmiş teslimat değişmez; onaylanan düzeltme bir fark kaydı oluşturur.</p><div class="izgara" id="liste"></div>`);
  const l = await guvenli(() => api('GET', '/teslimatlar?durum=KABUL_EDILDI,ODENDI')) || [];
  $('#liste').innerHTML = l.length ? l.map(t => teslimatKart(t, `<button class="btn ikincil kucuk">Düzeltme talebi</button>`)).join('') : '<div class="bos">Kayıt yok.</div>';
  $$('#liste .kart').forEach(k => $('button', k).onclick = () => duzeltmeTalebi(l.find(x => x.id == k.dataset.id), alanlar));
}
async function ekranRandevuPersonel() {
  const bugun = bugunTR();
  ciz(`<h2>Randevular</h2><div class="iki"><div class="kart"><div class="satir ara"><h3>Gün</h3><input type="date" id="tarih" value="${bugun}" min="${bugun}" style="width:auto"></div><div id="liste"></div></div>
    <div class="kart"><h3>Telefonla randevu ver</h3><div id="ara"></div><div id="secili"></div><div id="dilim" style="margin-top:12px"></div></div></div>`);
  let secili = null;
  const yukle = async () => {
    const t = $('#tarih').value, l = await guvenli(() => api('GET', '/randevular?tarih=' + t)) || [];
    const adlar = await Promise.all(l.map(x => api('GET', '/ureticiler/' + x.uretici_id).catch(() => null)));
    $('#liste').innerHTML = l.length ? `<table>${l.map((x, i) => `<tr><td><b>${x.baslangic.slice(11, 16)}</b></td><td>${esc(adlar[i] ? adlar[i].ad_soyad : '')}</td><td>${etiket(x.durum, R_DURUM)}</td><td>${x.durum === 'ALINDI' ? `<button class="btn ikincil kucuk" data-id="${x.id}">İptal</button>` : ''}</td></tr>`).join('')}</table>` : '<div class="bos">Randevu yok.</div>';
    $$('#liste button').forEach(b => b.onclick = async () => { await guvenli(() => api('POST', `/randevular/${b.dataset.id}/iptal`), 'Randevu iptal edildi.'); yukle(); });
    dilimSecici($('#dilim'), t, async (bas, s) => { if (!secili) return bildir('Önce üreticiyi seçin.', true); await guvenli(() => api('POST', '/randevular', { uretici_id: secili.id, baslangic: bas }), `${s} randevusu verildi.`); yukle(); });
  };
  ureticiAra($('#ara'), u => { secili = u; $('#secili').innerHTML = `<div class="secilen-uretici">Seçilen üretici: <b>${esc(u.ad_soyad)}</b> <span class="soluk">${esc(u.uretici_no)}</span></div>`; });
  $('#tarih').onchange = yukle; yukle();
}
/* Üretici bilgilerini güncelle (ad, telefon, köy). TC değiştirilemez; her değişiklik denetim izine yazılır. */
async function bilgiGuncelle(u) {
  const v = await pencere('Bilgileri güncelle', [{ ad: 'ad_soyad', etiket: 'Ad soyad', deger: u.ad_soyad },
    { ad: 'telefon', etiket: 'Telefon', rakam: 11, yer: '05XXXXXXXXX', desen: '05[0-9]{9}', desenMesaj: 'Telefon 05 ile başlayan 11 haneli olmalı.', deger: u.telefon },
    { ad: 'koy_adres', etiket: 'Köy / adres (isteğe bağlı)', zorunlu: false, deger: u.koy_adres },
    { tip: 'bilgi', etiket: `TC kimlik no (${u.tc_kimlik_no || '—'}) değiştirilemez.` }]);
  if (!v) return null;
  const degisen = Object.fromEntries(Object.entries(v).filter(([k, d]) => d !== (u[k] || '')));  // yalnızca değişen alanlar gönderilir
  if (!Object.keys(degisen).length) { bildir('Değişiklik yok.'); return null; }
  return guvenli(() => api('PATCH', `/ureticiler/${u.id}`, { ...degisen, surum: u.surum }), 'Bilgiler güncellendi.');
}
async function ekranUreticiHesap() {
  ciz(`<h2>Üretici hesapları</h2><p class="soluk">Hesabı yalnızca üreticinin kimliğine bakarak, yüz yüze açın. Kullanıcı adı üretici numarasıdır.</p>
    <div class="iki"><div class="kart"><div id="ara"></div></div><div id="detay"></div></div>`);
  ureticiAra($('#ara'), function goster(u) {
    $('#detay').innerHTML = `<div class="kart"><h3>${esc(u.ad_soyad)}</h3><div class="buyuk-sayi">${esc(u.uretici_no)}</div><p class="soluk">${esc(u.telefon)}${u.koy_adres ? ' · ' + esc(u.koy_adres) : ''}</p><p class="soluk">Bu numarayı ve geçici şifreyi üreticiye kâğıtta verin.</p>
      <div class="satir"><button class="btn" id="hesap">Hesap aç</button><button class="btn ikincil" id="sifre">Geçici şifre ver</button><button class="btn ikincil" id="bilgi">Bilgileri güncelle</button></div></div>`;
    $('#bilgi').onclick = async () => { const r = await bilgiGuncelle(u); if (r) goster(r); };
    const sor = () => pencere('Geçici şifre', [{ ad: 'gecici_sifre', etiket: 'Geçici şifre (en az 8 karakter)' }]);
    $('#hesap').onclick = async () => { const v = await sor(); if (v) await guvenli(() => api('POST', `/ureticiler/${u.id}/hesap`, v), `Hesap açıldı: ${u.uretici_no}`); };
    $('#sifre').onclick = async () => { const v = await sor(); if (v) await guvenli(() => api('POST', `/ureticiler/${u.id}/gecici-sifre`, v), 'Geçici şifre verildi.'); };
  });
}

/* =================== KALİTE KONTROLCÜ =================== */
async function ekranOlcum() {
  ciz(`<div class="satir ara"><h2>Ölçüm kuyruğu</h2><button class="btn ikincil kucuk" id="yenile">↻ Yenile</button></div><div id="kaynakBilgi" class="soluk" style="margin-bottom:12px"></div><div class="izgara" id="liste"></div>`);
  const ALANLAR = [['citlak', 'Çıtlak %'], ['kusurlu', 'Kusurlu %'], ['nem', 'Nem %']];
  const okuma = {};  // teslimat no → cihaz okuması (B-14: bir okuma yalnızca o teslimatta ve bir kez kullanılır)
  let cihazAcik = false, okunuyor = false;
  const kipiAyarla = acik => {
    cihazAcik = acik;
    $$('#liste .kart').forEach(k => { $$('input', k).forEach(i => i.readOnly = acik); $('.cihaz-oku', k).classList.toggle('gizli', !acik); });
    $('#kaynakBilgi').innerHTML = acik ? '🔬 Değerler analiz cihazından okunur. Önce “Cihazla ölç”e basın, sonuç sabitlenince “Ölç ve sınıflandır”a basın.' : '✋ Elle giriş: ölçüm kayıtta “elle girildi” olarak işaretlenir.';
  };
  const durumYaz = (k, html) => $('.durum', k).innerHTML = html;
  // Cihaz aynı anda tek numune analiz eder: bir okuma sürerken bütün “Cihazla ölç” butonları kilitlenir.
  const butonlarKilit = x => $$('.cihaz-oku').forEach(b => b.disabled = x);
  const yukle = async () => {
    const l = (await guvenli(() => api('GET', '/teslimatlar?durum=TARTILDI,SINIFLANDIRILDI')) || []).filter(t => t.durum === 'TARTILDI' || t.itiraz_acik);
    $('#liste').innerHTML = l.length ? l.map(t => `<div class="kart" data-id="${t.id}"><div class="satir ara"><h3>#${t.id} · ${esc(t.uretici.ad_soyad)}</h3>${t.itiraz_acik ? '<span class="etiket mor">İtiraz</span>' : ''}</div>
      <div class="soluk">${TUR[t.tur]} · ${kg(t.net_kg)} · ${saatYaz(t.tartim_ani)}</div>
      <div class="satir" style="flex-wrap:nowrap;gap:8px">${ALANLAR.map(([a, e]) => `<div style="flex:1"><label>${e}</label><input name="${a}" inputmode="decimal" data-ondalik="2" data-maks="100"></div>`).join('')}</div>
      <button class="btn ikincil kucuk cihaz-oku" style="margin-top:8px;width:100%">🔬 Cihazla ölç</button><div class="durum" style="margin-top:8px"></div>
      <div class="satir ara" style="margin-top:12px"><button class="btn kaydet">Ölç ve sınıflandır</button><div class="sonuc"></div></div></div>`).join('') : '<div class="bos">Ölçüm bekleyen teslimat yok. 🌿</div>';
    kipiAyarla(cihazAcik);
    $$('#liste .kart').forEach(k => {
      const id = +k.dataset.id;
      $$('input', k).forEach(i => i.addEventListener('input', () => { if (!cihazAcik) { delete okuma[id]; durumYaz(k, '<span class="etiket">✋ elle</span>'); } }));
      $('.cihaz-oku', k).onclick = async () => {
        butonlarKilit(true); okunuyor = true; delete okuma[id]; durumYaz(k, '<span class="etiket">analiz ediliyor…</span>');
        try {
          await api('POST', '/analiz/basla', { teslimat_id: id });
          for (let i = 0; i < 40; i++) {
            const a = await api('GET', '/analiz/anlik');
            ALANLAR.forEach(([x]) => $(`[name=${x}]`, k).value = a[x].replace('.', ','));
            if (a.hazir) break;
            await new Promise(r => setTimeout(r, 250));
          }
          const r = await api('POST', '/analiz/oku', { teslimat_id: id });
          okuma[id] = r.okuma_id;
          ALANLAR.forEach(([x]) => $(`[name=${x}]`, k).value = r[x].replace('.', ','));
          durumYaz(k, '<span class="etiket yesil">🔒 cihazdan okundu</span>');
        } catch (h) {
          durumYaz(k, '');
          if (h.kod === 'CIHAZ_YOK') { kipiAyarla(false); bildir('Analiz cihazına bağlanılamadı; ölçümü elle girebilirsiniz.', true); }
          else bildir(h.message, true);
        } finally { butonlarKilit(false); okunuyor = false; }
      };
      $('.kaydet', k).onclick = async () => {
        let govde;
        if (okuma[id]) govde = { okuma_id: okuma[id] };
        else if (cihazAcik) return bildir('Önce “Cihazla ölç”e basın.', true);
        else {
          govde = {}; $$('input', k).forEach(i => govde[i.name] = i.value.replace(',', '.').trim());
          if (Object.values(govde).some(x => !x)) return bildir('Çıtlak, kusurlu ve nem değerlerinin üçünü de girin.', true);
        }
        const r = await guvenli(() => api('POST', `/teslimatlar/${id}/olcum`, govde));
        if (r) { delete okuma[id]; $('.sonuc', k).innerHTML = `<span class="sinif-rozet ${r.sinif === 'ISKARTA' ? 'iskarta' : ''}">${r.sinif === 'ISKARTA' ? 'Iskarta' : r.sinif}</span>`; bildir(r.durum === 'IPTAL' ? 'İkinci ölçüm de ıskarta: teslimat iptal edildi.' : `Sınıf: ${sinifYaz(r.sinif)}`); setTimeout(yukle, 1800); }
        else {
          // Kayıt reddedildiyse cihaz o arada açılmış ya da kapanmış olabilir; ekran cihazın şu anki durumuna geçer.
          const acik = await cihazKipi(); if (acik !== cihazAcik) kipiAyarla(acik);
          if (cihazAcik && !okuma[id]) bildir('Ölçümü cihazdan okuyun.', true);
        }
      };
    });
  };
  // Otomatik yenileme, okuma sürerken ya da yazılmış/okunmuş bir değer varken ekranı silmez.
  const mesgul = () => okunuyor || Object.keys(okuma).length > 0 || $$('#liste input').some(i => i.value.trim());
  $('#yenile').onclick = yukle;
  // Sayfa açılırken analiz cihazına bakılır: cihaz kapalıysa elle giriş baştan açık gelir (B-14 eki).
  const cihazVarMi = async () => { try { await api('GET', '/analiz/anlik'); return true; } catch (h) { return h.kod !== 'CIHAZ_YOK'; } };
  const cihazKipi = async () => !!oa && oa.kaynak === 'simulator' && await cihazVarMi();
  const oa = await guvenli(() => api('GET', '/olcum-ayari'));
  cihazAcik = await cihazKipi();
  await yukle(); yenileHer(15, () => { if (!mesgul()) yukle(); });
}
async function ekranOlcumDuzelt() {
  ciz(`<h2>Ölçüm düzeltme talebi</h2><p class="soluk">Yanlış yazılan bir ölçüm için talep açın; yönetici onaylar.</p><div class="izgara" id="liste"></div>`);
  const l = await guvenli(() => api('GET', '/teslimatlar?durum=SINIFLANDIRILDI,KABUL_EDILDI,ODENDI')) || [];
  $('#liste').innerHTML = l.length ? l.map(t => teslimatKart(t, `<button class="btn ikincil kucuk">Ölçümü düzelt</button>`)).join('') : '<div class="bos">Kayıt yok.</div>';
  $$('#liste .kart').forEach(k => $('button', k).onclick = async () => {
    const v = await pencere(`#${k.dataset.id} ölçüm düzeltme`, [{ ad: 'citlak', etiket: 'Çıtlak %', ondalik: 2, maks: 100 }, { ad: 'kusurlu', etiket: 'Kusurlu %', ondalik: 2, maks: 100 }, { ad: 'nem', etiket: 'Nem %', ondalik: 2, maks: 100 }, { ad: 'neden', etiket: 'Neden' }], 'Talebi gönder');
    const n = x => x.replace(',', '.');
    if (v) await guvenli(() => api('POST', `/teslimatlar/${k.dataset.id}/duzeltme-talebi`, { alan: 'olcum', yeni_deger: { citlak: n(v.citlak), kusurlu: n(v.kusurlu), nem: n(v.nem) }, neden: v.neden }), 'Talep gönderildi.');
  });
}

/* =================== MUHASEBE =================== */
async function ekranOdenmemis() {
  ciz(`<h2>Ödenmemişler</h2><div class="izgara" id="liste"></div>`);
  const l = await guvenli(() => api('GET', '/raporlar/odenmemis')) || [];
  const gruplar = {}; l.forEach(x => (gruplar[x.uretici.id] = gruplar[x.uretici.id] || { u: x.uretici, k: [] }).k.push(x));
  const g = Object.values(gruplar);
  $('#liste').innerHTML = g.length ? g.map(({ u, k }) => `<div class="kart" data-u="${u.id}"><h3>${esc(u.ad_soyad)}</h3>
    ${k.map(x => `<label class="satir ara" style="font-weight:600"><span><input type="checkbox" checked style="width:auto" data-tur="${x.tur}" data-id="${x.id}" data-t="${x.odenecek}"> ${x.tur === 'FARK' ? 'Fark ödemesi' : 'Teslimat'} #${x.id}</span><b>${tl(x.odenecek)}</b></label>`).join('')}
    <div class="secim" style="margin-top:12px"><button data-y="nakit" class="secili">💵 Nakit</button><button data-y="havale">🏦 Havale</button></div>
    <div class="satir ara" style="margin-top:12px"><span class="buyuk-sayi toplam">0</span><button class="btn">Öde</button></div></div>`).join('') : '<div class="bos">Ödenmemiş kayıt yok. 🎉</div>';
  $$('#liste .kart').forEach(k => {
    let yontem = 'nakit';
    const topla = () => $('.toplam', k).textContent = tl($$('input:checked', k).reduce((a, i) => a + Number(i.dataset.t), 0));
    $$('input', k).forEach(i => i.onchange = topla); topla();
    $$('.secim button', k).forEach(b => b.onclick = () => { yontem = b.dataset.y; $$('.secim button', k).forEach(x => x.classList.toggle('secili', x === b)); });
    $('.btn:not(.secim button)', k).onclick = async () => {
      const sec = $$('input:checked', k);
      if (!sec.length) return bildir('En az bir kalem seçin.', true);
      const toplam = sec.reduce((a, i) => a + Number(i.dataset.t), 0);
      if (!await onayla(`${$('h3', k).textContent} için ${sec.length} kalem, ${tl(toplam)} ${yontem === 'nakit' ? 'nakit' : 'havale'} ödeme kaydedilecek. Onaylıyor musunuz?`)) return;
      const r = await guvenli(() => api('POST', '/odemeler', { teslimat_idleri: sec.filter(i => i.dataset.tur === 'TESLIMAT').map(i => +i.dataset.id), fark_idleri: sec.filter(i => i.dataset.tur === 'FARK').map(i => +i.dataset.id), yontem }));
      if (r) { bildir(`${tl(r.tutar)} ödendi.`); ekranOdenmemis(); }
    };
  });
}
async function ekranCari() {
  ciz(`<h2>Üretici cari hesabı</h2><div class="iki"><div class="kart"><div id="ara"></div></div><div id="detay"></div></div>`);
  const goster = async u => {
    const e = await guvenli(() => api('GET', `/ureticiler/${u.id}/ekstre`)); if (!e) return;
    const d = await guvenli(() => api('GET', `/ureticiler/${u.id}`));
    $('#detay').innerHTML = `<div class="kart">${ekstreHtml(e)}<div class="soluk" style="margin-top:10px">IBAN: ${esc(d && d.iban || 'kayıtlı değil')}</div>
      <div class="satir" style="margin-top:12px"><button class="btn" id="avans">Avans ver</button><button class="btn ikincil" id="iban">IBAN güncelle</button></div></div>`;
    $('#avans').onclick = async () => { const v = await pencere('Avans ver', [{ ad: 'tutar', etiket: 'Tutar (TL)', ondalik: 2 }]); if (v && await guvenli(() => api('POST', `/ureticiler/${u.id}/avans`, { tutar: v.tutar.replace(',', '.') }), 'Avans verildi.')) goster(u); };
    $('#iban').onclick = async () => { const v = await pencere('IBAN güncelle', [{ ad: 'iban', etiket: 'IBAN (TR ile başlayan 26 karakter)', deger: d && d.iban }]); if (v && await guvenli(() => api('PUT', `/ureticiler/${u.id}/iban`, v), 'IBAN güncellendi.')) goster(u); };
  };
  ureticiAra($('#ara'), goster);
}
async function ekranOdemeler() {
  ciz(`<h2>Ödemeler</h2><div class="kart tablo-kap" id="liste"></div>`);
  const l = await guvenli(() => api('GET', '/odemeler')) || [];
  $('#liste').innerHTML = l.length ? `<table><tr><th>#</th><th>Tarih</th><th>Tutar</th><th>Yöntem</th><th>Kalemler</th><th>Durum</th><th></th></tr>${l.map(o => `<tr><td>${o.id}</td><td>${saatYaz(o.zaman)}</td><td><b>${tl(o.tutar)}</b></td><td>${o.yontem === 'nakit' ? 'Nakit' : 'Havale'}</td><td class="soluk">${[...o.teslimatlar.map(x => 'T#' + x), ...o.farklar.map(x => 'F#' + x)].join(', ')}</td><td>${o.durum === 'GECERLI' ? '<span class="etiket yesil">Geçerli</span>' : '<span class="etiket kirmizi">İptal</span>'}</td><td>${o.durum === 'GECERLI' ? `<button class="btn ikincil kucuk" data-id="${o.id}">İptal talebi</button>` : ''}</td></tr>`).join('')}</table>` : '<div class="bos">Ödeme yok.</div>';
  $$('#liste button').forEach(b => b.onclick = async () => { const v = await pencere('Ödeme iptal talebi', [{ ad: 'neden', etiket: 'Neden' }], 'Talebi gönder'); if (v) await guvenli(() => api('POST', `/odemeler/${b.dataset.id}/iptal-talebi`, v), 'Talep yöneticiye gönderildi.'); });
}

/* =================== YÖNETİCİ =================== */
async function ekranOzet() {
  ciz(`<h2>Genel görünüm</h2><div class="izgara" id="sayilar"></div><div class="kart" style="margin-top:18px"><h3>Depo stoku</h3><div id="stok"></div></div>`);
  const [s, t, d] = await Promise.all([guvenli(() => api('GET', '/stok')), guvenli(() => api('GET', '/talepler?durum=ACIK')), guvenli(() => api('GET', '/teslimatlar?tarih=' + bugunTR()))]);
  const kabul = (d || []).filter(x => ['KABUL_EDILDI', 'ODENDI'].includes(x.durum));
  $('#sayilar').innerHTML = [['Bugünkü teslimat', (d || []).length], ['Bugün alınan', kg(kabul.reduce((a, x) => a + Number(x.net_kg), 0))], ['Onay bekleyen talep', (t || []).length]]
    .map(([e, v]) => `<div class="kart"><div class="soluk">${e}</div><div class="buyuk-sayi">${v}</div></div>`).join('');
  if (s) $('#stok').innerHTML = `<table><tr><th></th><th>1. sınıf</th><th>2. sınıf</th><th>3. sınıf</th></tr>${['kuru', 'yas'].map(x => `<tr><td><b>${TUR[x]}</b></td>${['1', '2', '3'].map(c => `<td>${kg(s[x][c])}</td>`).join('')}</tr>`).join('')}</table>`;
}
async function ekranFiyat() {
  ciz(`<h2>Günün fiyatları</h2><p class="soluk">Fiyat girildiği andan itibaren geçerlidir; teslimata tartım anındaki fiyat uygulanır. Üst sınıf alt sınıftan ucuz olamaz.</p>
    <div class="kart"><div id="tablo"></div><button class="btn tam" id="kaydet">Fiyatları kaydet</button></div>`);
  const f = await guvenli(() => api('GET', '/fiyatlar/bugun')); if (!f) return;
  $('#tablo').innerHTML = `<table><tr><th></th><th>1. sınıf</th><th>2. sınıf</th><th>3. sınıf</th></tr>${['kuru', 'yas'].map(t => `<tr><td><b>${TUR[t]}</b></td>${['1', '2', '3'].map(s => `<td><input data-t="${t}" data-s="${s}" value="${f[t][s] ? f[t][s].fiyat.replace('.', ',') : ''}" inputmode="decimal" data-ondalik="2" placeholder="TL/kg">${f[t][s] ? `<button class="btn ikincil kucuk" style="margin-top:6px" data-duzelt="${f[t][s].id}">Yanlış girdim</button>` : ''}</td>`).join('')}</tr>`).join('')}</table>`;
  $$('[data-duzelt]').forEach(b => b.onclick = async () => { const v = await pencere('Fiyat düzeltme (kabul edilmemiş teslimatlar etkilenir)', [{ ad: 'fiyat', etiket: 'Doğru fiyat', ondalik: 2 }, { ad: 'neden', etiket: 'Neden' }]); if (v && await guvenli(() => api('POST', `/fiyatlar/${b.dataset.duzelt}/duzelt`, { fiyat: v.fiyat.replace(',', '.'), neden: v.neden }), 'Fiyat düzeltildi.')) ekranFiyat(); });
  $('#kaydet').onclick = async () => {
    for (const t of ['kuru', 'yas']) {
      const yeni = $$(`input[data-t="${t}"]`).filter(i => i.value.trim() && (!f[t][i.dataset.s] || Number(i.value.replace(',', '.')) !== Number(f[t][i.dataset.s].fiyat)));
      const dusuyor = yeni.some(i => f[t][i.dataset.s] && Number(i.value.replace(',', '.')) < Number(f[t][i.dataset.s].fiyat));
      for (const i of (dusuyor ? yeni.reverse() : yeni)) {
        const ok = await guvenli(() => api('POST', '/fiyatlar', { tur: t, sinif: i.dataset.s, fiyat: Number(i.value.replace(',', '.')).toFixed(2) }));
        if (!ok) return;
      }
    }
    bildir('Fiyatlar kaydedildi.'); ekranFiyat();
  };
}
async function ekranTalepler() {
  ciz(`<div class="satir ara"><h2>Onay bekleyen talepler</h2><button class="btn ikincil kucuk" id="yenile">↻ Yenile</button></div><div class="izgara" id="liste"></div>`);
  const AD = { brut_kg: 'Brüt', dara_kg: 'Dara', uretici_id: 'Üretici', olcum: 'Ölçüm', birim_fiyat: 'Birim fiyat', durum: 'Ödeme iptali' };
  const yaz = v => v && typeof v === 'object' ? Object.entries(v).map(([a, b]) => `${a} ${b}`).join(', ') : esc(v);
  const yukle = async () => {
    const l = await guvenli(() => api('GET', '/talepler?durum=ACIK')) || [];
    $('#liste').innerHTML = l.length ? l.map(t => `<div class="kart" data-id="${t.id}"><div class="satir ara"><h3>${t.nesne === 'odeme' ? 'Ödeme' : 'Teslimat'} #${t.nesne_id}</h3><span class="etiket mor">${AD[t.alan] || t.alan}</span></div>
      <div style="margin:10px 0"><span class="soluk">${yaz(t.eski_deger)}</span> → <b>${yaz(t.yeni_deger)}</b></div>
      <div class="soluk">“${esc(t.neden)}” · ${esc(t.acan)} · ${saatYaz(t.zaman)}</div>
      <div class="satir" style="margin-top:12px"><button class="btn kucuk" data-a="onayla">✓ Onayla</button><button class="btn tehlike kucuk" data-a="reddet">Reddet</button></div></div>`).join('') : '<div class="bos">Onay bekleyen talep yok.</div>';
    $$('#liste .kart').forEach(k => $$('button', k).forEach(b => b.onclick = async () => {
      if (b.dataset.a === 'onayla') await guvenli(() => api('POST', `/talepler/${k.dataset.id}/onayla`), 'Talep onaylandı.');
      else { const v = await pencere('Talebi reddet', [{ ad: 'neden', etiket: 'Red nedeni' }], 'Reddet'); if (v) await guvenli(() => api('POST', `/talepler/${k.dataset.id}/reddet`, v), 'Talep reddedildi.'); }
      yukle();
    }));
  };
  $('#yenile').onclick = yukle; await yukle(); yenileHer(20, yukle);
}
async function ekranAyarlar() {
  ciz(`<h2>Ayarlar</h2><div class="iki"><div><div class="kart"><h3>Haftalık mal kabul saatleri</h3><div id="mesai"></div><button class="btn tam" id="mesaiKaydet">Kaydet</button></div>
    <div class="kart" style="margin-top:18px"><h3>Tek gün için istisna</h3><label>Tarih</label><input type="date" id="iTarih"><div class="satir" style="flex-wrap:nowrap;gap:10px"><div style="flex:1"><label>Açılış</label><input type="time" id="iAc"></div><div style="flex:1"><label>Kapanış</label><input type="time" id="iKap"></div></div>
    <label><input type="checkbox" id="iKapali" style="width:auto"> Bu gün kapalı</label><button class="btn tam" id="istisna">Kaydet</button></div></div>
    <div><div class="kart"><h3>Tartım kaynağı (kantar portu)</h3><select id="kaynak"><option value="simulator">Kantar (simülatör)</option><option value="elle">Elle giriş</option></select><p class="soluk">Kantara bağlanılamazsa elle giriş kendiliğinden açılır ve tartım “elle girildi” olarak işaretlenir.</p><button class="btn tam" id="kaynakKaydet">Kaydet</button></div>
    <div class="kart" style="margin-top:18px"><h3>Ölçüm kaynağı (analiz cihazı portu)</h3><select id="okaynak"><option value="simulator">Analiz cihazı (simülatör)</option><option value="elle">Elle giriş</option></select><p class="soluk">Analiz cihazına bağlanılamazsa elle giriş kendiliğinden açılır ve ölçüm “elle girildi” olarak işaretlenir.</p><button class="btn tam" id="okaynakKaydet">Kaydet</button></div>
    <div class="kart" style="margin-top:18px"><h3>Randevu dilim kapasitesi</h3><input type="number" min="1" id="kapasite"><button class="btn tam" id="kapKaydet">Kaydet</button></div>
    <div class="kart" style="margin-top:18px"><h3>Kesintiler</h3><div id="kesintiler"></div><button class="btn ikincil tam" id="kesintiEkle">+ Kesinti ekle</button></div>
    <div class="kart" style="margin-top:18px"><h3>Kalite eşikleri</h3><div id="esik" class="tablo-kap"></div><button class="btn tam" id="esikKaydet">Kaydet</button></div></div></div>`);
  const [m, k, e, kes, ta, oa] = await Promise.all(['/mesai/haftalik', '/randevu-ayari', '/kalite-esikleri', '/kesintiler', '/tartim-ayari', '/olcum-ayari'].map(y => guvenli(() => api('GET', y))));
  $('#kaynak').value = ta.kaynak;
  $('#okaynak').value = oa.kaynak;
  $('#okaynakKaydet').onclick = () => guvenli(() => api('PUT', '/olcum-ayari', { kaynak: $('#okaynak').value }), 'Ölçüm kaynağı kaydedildi.');
  $('#kaynakKaydet').onclick = () => guvenli(() => api('PUT', '/tartim-ayari', { kaynak: $('#kaynak').value }), 'Tartım kaynağı kaydedildi.');
  $('#mesai').innerHTML = `<table>${GUNLER.map((g, i) => `<tr data-g="${g}"><td><b>${GUN_ADI[i]}</b></td><td><input type="time" class="ac" value="${m[g].acilis || '08:00'}"></td><td><input type="time" class="kap" value="${m[g].kapanis || '18:00'}"></td><td><label style="margin:0"><input type="checkbox" class="kapali" style="width:auto" ${m[g].kapali ? 'checked' : ''}> Kapalı</label></td></tr>`).join('')}</table>`;
  $('#mesaiKaydet').onclick = () => { const v = {}; $$('#mesai tr').forEach(r => v[r.dataset.g] = $('.kapali', r).checked ? { kapali: true } : { acilis: $('.ac', r).value, kapanis: $('.kap', r).value }); guvenli(() => api('PUT', '/mesai/haftalik', v), 'Mesai saatleri kaydedildi.'); };
  $('#istisna').onclick = () => { const t = $('#iTarih').value; if (!t) return bildir('Tarih seçin.', true); guvenli(() => api('PUT', '/mesai/istisna/' + t, $('#iKapali').checked ? { kapali: true } : { acilis: $('#iAc').value, kapanis: $('#iKap').value }), 'İstisna kaydedildi.'); };
  $('#kapasite').value = k.dilim_kapasitesi;
  $('#kapKaydet').onclick = () => guvenli(() => api('PUT', '/randevu-ayari', { dilim_kapasitesi: Number($('#kapasite').value) }), 'Kapasite kaydedildi.');
  $('#kesintiler').innerHTML = kes.length ? `<table>${kes.map(x => `<tr><td>${esc(x.ad)}</td><td>${x.tip === 'oran' ? '%' + x.deger : tl(x.deger)}</td><td><button class="btn ikincil kucuk" data-id="${x.id}">Değiştir</button></td></tr>`).join('')}</table>` : '<div class="bos">Kesinti yok.</div>';
  $$('#kesintiler button').forEach(b => b.onclick = async () => { const v = await pencere('Yeni değer (şu andan itibaren geçerli)', [{ ad: 'deger', etiket: 'Değer', ondalik: 2 }]); if (v && await guvenli(() => api('PATCH', '/kesintiler/' + b.dataset.id, { deger: v.deger.replace(',', '.') }), 'Kesinti güncellendi.')) ekranAyarlar(); });
  $('#kesintiEkle').onclick = async () => { const v = await pencere('Kesinti ekle', [{ ad: 'ad', etiket: 'Ad' }, { ad: 'tip', etiket: 'Tür', tip: 'secim', secenekler: [['oran', 'Oran (%)'], ['sabit', 'Sabit tutar (TL)']] }, { ad: 'deger', etiket: 'Değer', ondalik: 2 }]); if (v && await guvenli(() => api('POST', '/kesintiler', { ...v, deger: v.deger.replace(',', '.') }), 'Kesinti eklendi.')) ekranAyarlar(); };
  $('#esik').innerHTML = `<table><tr><th></th><th>Çıtlak ≥</th><th>Kusurlu ≤</th><th>Nem ≤</th></tr>${['kuru', 'yas'].flatMap(t => ['1', '2', '3'].map(s => `<tr data-t="${t}" data-s="${s}"><td><b>${TUR[t]} ${s}</b></td>${['citlak_en_az', 'kusurlu_en_fazla', 'nem_en_fazla'].map(a => `<td><input class="${a}" value="${e[t][s] ? e[t][s][a].replace('.', ',') : ''}" inputmode="decimal" data-ondalik="2" data-maks="100"></td>`).join('')}</tr>`)).join('')}</table>`;
  $('#esikKaydet').onclick = () => { const v = { kuru: {}, yas: {} }; $$('#esik tr[data-t]').forEach(r => v[r.dataset.t][r.dataset.s] = Object.fromEntries(['citlak_en_az', 'kusurlu_en_fazla', 'nem_en_fazla'].map(a => [a, $('.' + a, r).value.replace(',', '.')]))); guvenli(() => api('PUT', '/kalite-esikleri', v), 'Eşikler kaydedildi.'); };
}
async function ekranKullanicilar() {
  ciz(`<div class="satir ara"><h2>Kullanıcılar</h2><button class="btn" id="yeni">+ Personel ekle</button></div><div class="kart tablo-kap" id="liste"></div>`);
  const l = await guvenli(() => api('GET', '/kullanicilar')) || [];
  $('#liste').innerHTML = `<table><tr><th>Kullanıcı</th><th>Rol</th><th>Durum</th><th></th></tr>${l.map(u => `<tr><td><b>${esc(u.kullanici_adi)}</b></td><td>${ROL_ADI[u.rol]}</td><td>${u.aktif ? '<span class="etiket yesil">Aktif</span>' : '<span class="etiket kirmizi">Kapalı</span>'}</td><td>${u.rol === 'uretici' ? '' : u.kullanici_adi === BEN.kullanici_adi ? '<span class="soluk">(siz)</span>' : `<button class="btn ikincil kucuk" data-id="${u.id}">${u.aktif ? 'Hesabı kapat' : 'Hesabı aç'}</button>`}</td></tr>`).join('')}</table>`;
  $$('#liste button').forEach(b => b.onclick = async () => { const u = l.find(x => x.id == b.dataset.id); if (await guvenli(() => api('PATCH', '/kullanicilar/' + u.id, { aktif: !u.aktif, surum: u.surum }), 'Güncellendi.')) ekranKullanicilar(); });
  $('#yeni').onclick = async () => { const v = await pencere('Personel ekle', [{ ad: 'kullanici_adi', etiket: 'Kullanıcı adı' }, { ad: 'sifre', etiket: 'Şifre (en az 8 karakter)', tip: 'password' }, { ad: 'rol', etiket: 'Rol', tip: 'secim', secenekler: [['kantarci', 'Kantarcı'], ['kalite_kontrolcu', 'Kalite kontrolcü'], ['muhasebe', 'Muhasebe'], ['yonetici', 'Yönetici']] }]); if (v && await guvenli(() => api('POST', '/kullanicilar', v), 'Personel eklendi.')) ekranKullanicilar(); };
}
async function ekranUreticiYonet() {
  ciz(`<h2>Üreticiler</h2><div class="iki"><div class="kart"><div id="ara"></div></div><div id="detay"></div></div>`);
  const goster = u => {
    $('#detay').innerHTML = `<div class="kart"><h3>${esc(u.ad_soyad)}</h3><div class="soluk">${esc(u.uretici_no)} · TC ${esc(u.tc_kimlik_no)} · ${esc(u.telefon)}</div>
      <div style="margin:10px 0">${u.aktif ? '<span class="etiket yesil">Aktif</span>' : '<span class="etiket kirmizi">Pasif</span>'}</div>
      <div class="satir"><button class="btn ${u.aktif ? 'tehlike' : ''}" id="durum">${u.aktif ? 'Pasifleştir' : 'Aktifleştir'}</button><button class="btn ikincil" id="sifre">Geçici şifre ver</button><button class="btn ikincil" id="bilgi">Bilgileri güncelle</button></div></div>`;
    $('#bilgi').onclick = async () => { const r = await bilgiGuncelle(u); if (r) goster(r); };
    $('#durum').onclick = async () => { const r = await guvenli(() => api('POST', `/ureticiler/${u.id}/${u.aktif ? 'pasiflestir' : 'aktiflestir'}`), 'Güncellendi.'); if (r) goster(r); };
    $('#sifre').onclick = async () => { const v = await pencere('Geçici şifre', [{ ad: 'gecici_sifre', etiket: 'Geçici şifre (en az 8 karakter)' }]); if (v) guvenli(() => api('POST', `/ureticiler/${u.id}/gecici-sifre`, v), 'Geçici şifre verildi.'); };
  };
  ureticiAra($('#ara'), goster, 'TC, üretici no ya da ad ile ara', true);
}
async function ekranStok() {
  ciz(`<h2>Depo stoku</h2><div class="iki"><div class="kart"><div id="mevcut"></div><h3 style="margin-top:18px">Hareketler</h3><div id="hareket" class="tablo-kap"></div></div>
    <div class="kart"><h3>Stoktan çıkış</h3><label>Tür</label><select id="tur"><option value="kuru">Kuru</option><option value="yas">Yaş</option></select>
    <label>Sınıf</label><select id="sinif"><option>1</option><option>2</option><option>3</option></select><label>Miktar (kg)</label><input id="miktar" class="buyuk" inputmode="decimal" data-ondalik="1">
    <label>Neden</label><select id="neden"><option value="satis">Satış</option><option value="fire">Fire</option><option value="kuruma">Kuruma</option></select><button class="btn tam" id="cik">Çıkışı kaydet</button></div></div>`);
  const r = await guvenli(() => api('GET', '/raporlar/stok')); if (!r) return;
  $('#mevcut').innerHTML = `<table><tr><th></th><th>1. sınıf</th><th>2. sınıf</th><th>3. sınıf</th></tr>${['kuru', 'yas'].map(x => `<tr><td><b>${TUR[x]}</b></td>${['1', '2', '3'].map(c => `<td class="buyuk-sayi" style="font-size:1.3rem">${kg(r.mevcut[x][c])}</td>`).join('')}</tr>`).join('')}</table>`;
  $('#hareket').innerHTML = `<table><tr><th>Tarih</th><th>Kalem</th><th>Miktar</th><th>Neden</th></tr>${r.hareketler.slice(-50).reverse().map(h => `<tr><td>${saatYaz(h.zaman)}</td><td>${TUR[h.tur]} ${h.sinif}</td><td>${kg(h.miktar_kg)}</td><td>${esc(STOK_NEDEN[h.neden] || h.neden)}${h.satis_id ? ' #' + h.satis_id : ''}</td></tr>`).join('')}</table>`;
  $('#cik').onclick = async () => { if (await guvenli(() => api('POST', '/stok/cikis', { tur: $('#tur').value, sinif: $('#sinif').value, miktar_kg: $('#miktar').value.replace(',', '.'), neden: $('#neden').value }), 'Çıkış kaydedildi.')) ekranStok(); };
}
// Oturum boyunca hatırlanan seçimler: sayfa değişince kaybolmaz, çıkışta ya da sayfa yenilenince sıfırlanır.
const SECIM = { raporB: null, raporS: null, denetimNesne: '', denetimId: '' };
function tarihYaz(t) { return t ? new Date(t + 'T12:00:00').toLocaleDateString('tr-TR', { dateStyle: 'short' }) : '—'; }
async function ekranRaporlar() {
  const bugun = bugunTR();
  ciz(`<h2>Günlük alım raporu</h2><div class="kart"><div class="satir"><label style="margin:0">Başlangıç</label><input type="date" id="b" value="${SECIM.raporB || bugun}" style="width:auto"><label style="margin:0">Bitiş</label><input type="date" id="s" value="${SECIM.raporS || bugun}" style="width:auto"><button class="btn kucuk" id="getir">Göster</button><button class="btn ikincil kucuk" onclick="window.print()">Yazdır</button></div><div id="tablo" class="tablo-kap" style="margin-top:14px"></div></div>`);
  const getir = async () => {
    SECIM.raporB = $('#b').value; SECIM.raporS = $('#s').value;
    const l = await guvenli(() => api('GET', `/raporlar/gunluk-alim?baslangic=${$('#b').value}&bitis=${$('#s').value}`)) || [];
    const top = l.filter(x => ['KABUL_EDILDI', 'ODENDI'].includes(x.durum));
    $('#tablo').innerHTML = `<table><tr><th>#</th><th>Tarih</th><th>Üretici</th><th>Tür</th><th>Sınıf</th><th>Net</th><th>Tutar (kesinti öncesi)</th><th>Durum</th></tr>${l.map(x => `<tr><td><a href="#" class="tgecmis" data-id="${x.id}" title="Bu teslimatın denetim izi">#${x.id}</a></td><td>${tarihYaz(x.tarih)}</td><td>${esc(x.uretici)}</td><td>${TUR[x.tur]}</td><td>${sinifYaz(x.sinif)}</td><td>${kg(x.net_kg)}</td><td>${tl(x.teslimat_tutari)}</td><td>${etiket(x.durum)}</td></tr>`).join('')}
      <tr><td colspan="5"><b>Alınan toplam</b></td><td><b>${kg(top.reduce((a, x) => a + Number(x.net_kg), 0))}</b></td><td><b>${tl(top.reduce((a, x) => a + Number(x.teslimat_tutari || 0), 0))}</b></td><td></td></tr></table>`;
  };
  // Teslimat numarasına tıklayınca Denetim izi o teslimatla açılır.
  $('#tablo').addEventListener('click', e => { const a = e.target.closest('.tgecmis'); if (!a) return; e.preventDefault();
    SECIM.denetimNesne = 'teslimat'; SECIM.denetimId = a.dataset.id; menuSec(EKRANLAR.yonetici.findIndex(x => x[2] === ekranDenetim)); });
  $('#getir').onclick = getir; getir();
}
async function ekranDenetim() {
  ciz(`<h2>Denetim izi</h2><div class="kart"><div class="satir"><select id="nesne" style="width:auto"><option value="">Hepsi</option><option value="teslimat">Teslimat</option><option value="uretici">Üretici</option><option value="odeme">Ödeme</option><option value="fiyat">Fiyat</option><option value="talep">Talep</option><option value="kullanici">Kullanıcı</option></select><input id="nid" placeholder="Kayıt no" style="width:140px"><button class="btn kucuk" id="getir">Göster</button></div><div id="tablo" class="tablo-kap" style="margin-top:14px"></div></div>`);
  $('#nesne').value = SECIM.denetimNesne; $('#nid').value = SECIM.denetimId;
  const getir = async () => {
    SECIM.denetimNesne = $('#nesne').value; SECIM.denetimId = $('#nid').value;
    const q = new URLSearchParams(); if ($('#nesne').value) q.set('nesne', $('#nesne').value); if ($('#nid').value) q.set('id', $('#nid').value);
    const l = (await guvenli(() => api('GET', '/denetim-izi?' + q)) || []).slice(-200).reverse();
    $('#tablo').innerHTML = `<table><tr><th>Zaman</th><th>Kim</th><th>Kayıt</th><th>İşlem</th><th>Alan</th><th>Eski → Yeni</th><th>Neden</th></tr>${l.map((k, i) => {
      const uzun = denetimUzun(k.eski) || denetimUzun(k.yeni);
      const deger = uzun ? `${esc(DENETIM_OZET[k.islem] || (k.alan || k.islem) + ' güncellendi')} <button class="btn ikincil kucuk detay" data-i="${i}">Detay</button>`
        : `${esc(denetimDeger(k.eski))} → ${esc(denetimDeger(k.yeni))}`;
      return `<tr><td>${saatYaz(k.zaman)}</td><td>${esc(k.kullanici)}</td><td>${esc(k.nesne)}${k.nesne_id != null ? ' #' + k.nesne_id : ''}</td><td>${esc(k.islem)}</td><td>${esc(k.alan)}</td><td>${deger}</td><td class="soluk">${esc(k.neden)}</td></tr>`
        + (uzun ? `<tr class="denetim-detay gizli" id="detay${i}"><td colspan="7"><b>Eski:</b> ${denetimAyrinti(k.eski)}<b>Yeni:</b> ${denetimAyrinti(k.yeni)}</td></tr>` : '');
    }).join('')}</table>`;
    $$('#tablo .detay').forEach(b => b.onclick = () => { const d = $('#detay' + b.dataset.i); d.classList.toggle('gizli'); b.textContent = d.classList.contains('gizli') ? 'Detay' : 'Kapat'; });
  };
  $('#getir').onclick = getir; getir();
}
/* Denetim izi gösterimi (9. madde): durum kodları Türkçe, uzun ayar değerleri özet + Detay ile. */
const DENETIM_OZET = { kalite_esikleri: 'Kalite eşikleri güncellendi', mesai_haftalik: 'Haftalık mal kabul saatleri güncellendi', mesai_istisna: 'Tek gün istisnası kaydedildi' };
const DURUM_ADI = { ...Object.fromEntries(Object.entries(DURUM).map(([k, v]) => [k, v[0]])), ...Object.fromEntries(Object.entries(R_DURUM).map(([k, v]) => [k, v[0]])), GECERLI: 'Geçerli', BEKLIYOR: 'Bekliyor', ONAYLANDI: 'Onaylandı', REDDEDILDI: 'Reddedildi', ISKARTA: 'Iskarta' };
function denetimDeger(v) { return v == null || v === '' ? '—' : (DURUM_ADI[v] || v); }
function denetimUzun(v) { return typeof v === 'string' && (v.length > 60 || /^[{\[]/.test(v.trim())); }
function denetimAyrinti(v) {
  if (v == null || v === '') return '<div>—</div>';
  let o; try { o = JSON.parse(String(v).replace(/'/g, '"').replace(/\bNone\b/g, 'null').replace(/\bTrue\b/g, 'true').replace(/\bFalse\b/g, 'false')); } catch { return `<div>${esc(v)}</div>`; }
  if (typeof o !== 'object' || o === null) return `<div>${esc(String(o))}</div>`;
  const satirlar = [];
  const gez = (x, yol) => {
    const ilkel = Object.entries(x).filter(([, d]) => typeof d !== 'object' || d === null);
    if (ilkel.length) satirlar.push(`<li>${yol.length ? `<b>${esc(yol.join(' · '))}:</b> ` : ''}${ilkel.map(([a, d]) => `${esc(a.replace(/_/g, ' '))} ${esc(d ?? '—')}`).join(', ')}</li>`);
    Object.entries(x).filter(([, d]) => typeof d === 'object' && d !== null).forEach(([a, d]) => gez(d, [...yol, a]));
  };
  gez(o, []);
  return `<ul>${satirlar.join('')}</ul>`;
}

/* =================== KOMİSYONCU SATIŞI (B-59–B-61) =================== */
async function ekranSatis() {
  ciz(`<h2>Komisyoncu satışı</h2><p class="soluk">İl dışı komisyoncuya satış. Tutar = miktar × kg fiyatı. Tahsilat sistem dışında yapılır; satış silinmez, gerekirse iptal edilir ve mal stoğa döner.</p>
    <div class="iki"><div><div class="kart"><h3>Yeni satış</h3>
      <label>Komisyoncu</label><select id="alici"></select>
      <div class="satir" style="flex-wrap:nowrap;gap:10px"><div style="flex:1"><label>Tür</label><select id="tur"><option value="kuru">Kuru</option><option value="yas">Yaş</option></select></div>
      <div style="flex:1"><label>Sınıf</label><select id="sinif"><option>1</option><option>2</option><option>3</option></select></div></div>
      <label>Miktar (kg) <span id="stokBilgi" class="soluk"></span></label><input id="miktar" class="buyuk" inputmode="decimal" data-ondalik="1" placeholder="0,0">
      <label>Kg fiyatı (TL)</label><input id="fiyat" inputmode="decimal" data-ondalik="2" placeholder="0,00">
      <div class="satir ara" style="margin-top:14px"><span class="soluk">Tutar</span><span class="net-goster" id="tutar">0,00 ₺</span></div>
      <button class="btn tam" id="sat">Satışı kaydet</button></div>
      <div class="kart" style="margin-top:18px"><div class="satir ara"><h3>Komisyoncular</h3><button class="btn ikincil kucuk" id="aliciEkle">+ Komisyoncu kaydı</button></div><div id="alicilar"></div></div></div>
    <div class="kart"><h3>Satışlar</h3><div id="liste" class="tablo-kap"></div></div></div>`);
  let stok = null, alicilar = [];
  const sayi = x => Number((x || '0').replace(',', '.'));
  const tutarYaz = () => $('#tutar').textContent = tl(sayi($('#miktar').value) * sayi($('#fiyat').value));
  const stokYaz = () => $('#stokBilgi').textContent = stok ? `· stokta ${kg(stok[$('#tur').value][$('#sinif').value])}` : '';
  ['miktar', 'fiyat'].forEach(i => $('#' + i).addEventListener('input', tutarYaz));
  ['tur', 'sinif'].forEach(i => $('#' + i).onchange = stokYaz);
  const aliciYukle = async () => {
    alicilar = await guvenli(() => api('GET', '/alicilar')) || [];
    const aktif = alicilar.filter(a => a.aktif);
    const onceki = $('#alici').value;
    $('#alici').innerHTML = aktif.length ? '<option value="">Komisyoncu seçin</option>' + aktif.map(a => `<option value="${a.id}">${esc(a.ad)} · ${esc(a.sehir)}</option>`).join('') : '<option value="">Önce komisyoncu kaydı açın</option>';
    if (aktif.some(a => String(a.id) === onceki)) $('#alici').value = onceki;
    $('#alicilar').innerHTML = alicilar.length ? `<table>${alicilar.map(a => `<tr><td><b>${esc(a.ad)}</b><div class="soluk">${esc(a.sehir)} · ${esc(a.telefon)}</div></td><td>${a.aktif ? '<span class="etiket yesil">Aktif</span>' : '<span class="etiket kirmizi">Pasif</span>'}</td><td><button class="btn ikincil kucuk" data-id="${a.id}">${a.aktif ? 'Pasifleştir' : 'Aktifleştir'}</button></td></tr>`).join('')}</table>` : '<div class="bos">Komisyoncu yok.</div>';
    $$('#alicilar button').forEach(b => b.onclick = async () => { const a = alicilar.find(x => x.id == b.dataset.id); if (await guvenli(() => api('PATCH', '/alicilar/' + a.id, { aktif: !a.aktif, surum: a.surum }), 'Güncellendi.')) aliciYukle(); });
  };
  const listeYukle = async () => {
    const [l, st] = await Promise.all([guvenli(() => api('GET', '/satislar')), guvenli(() => api('GET', '/stok'))]);
    stok = st; stokYaz();
    const gecerli = (l || []).filter(x => x.durum === 'GECERLI');
    $('#liste').innerHTML = (l || []).length ? `<table><tr><th>#</th><th>Komisyoncu</th><th>Kalem</th><th>Tutar</th><th></th></tr>${l.slice().reverse().map(x => `<tr><td>${x.id}</td><td>${esc(x.alici.ad)}<div class="soluk">${esc(x.alici.sehir)} · ${saatYaz(x.zaman)}</div></td><td>${TUR[x.tur]} ${x.sinif} · ${kg(x.miktar_kg)}<div class="soluk">kg ${tl(x.kg_fiyat)}</div></td><td><b>${tl(x.tutar)}</b></td><td>${x.durum === 'GECERLI' ? `<button class="btn ikincil kucuk" data-id="${x.id}">İptal</button>` : `<span class="etiket kirmizi" title="${esc(x.iptal_nedeni)}">İptal edildi</span>`}</td></tr>`).join('')}
      <tr><td colspan="2"><b>Geçerli satışlar</b></td><td><b>${kg(gecerli.reduce((a, x) => a + Number(x.miktar_kg), 0))}</b></td><td><b>${tl(gecerli.reduce((a, x) => a + Number(x.tutar), 0))}</b></td><td></td></tr></table>` : '<div class="bos">Satış yok.</div>';
    $$('#liste button').forEach(b => b.onclick = async () => { const v = await pencere(`#${b.dataset.id} satışını iptal et (mal stoğa döner)`, [{ ad: 'neden', etiket: 'İptal nedeni' }], 'İptal et'); if (v && await guvenli(() => api('POST', `/satislar/${b.dataset.id}/iptal`, v), 'Satış iptal edildi; mal stoğa döndü.')) listeYukle(); });
  };
  $('#aliciEkle').onclick = async () => {
    const v = await pencere('Komisyoncu kaydı', [{ ad: 'ad', etiket: 'Ad / unvan' }, { ad: 'sehir', etiket: 'Şehir' }, { ad: 'telefon', etiket: 'Telefon' }]);
    if (v && await guvenli(() => api('POST', '/alicilar', v), 'Komisyoncu kaydedildi.')) aliciYukle();
  };
  $('#sat').onclick = async () => {
    if (!$('#alici').value) return bildir(alicilar.some(a => a.aktif) ? 'Komisyoncu seçin.' : 'Önce komisyoncu kaydı açın.', true);
    const r = await guvenli(() => api('POST', '/satislar', { alici_id: +$('#alici').value, tur: $('#tur').value, sinif: $('#sinif').value, miktar_kg: $('#miktar').value.replace(',', '.'), kg_fiyat: $('#fiyat').value.replace(',', '.') }));
    if (r) { bildir(`Satış kaydedildi: ${tl(r.tutar)}`); $('#miktar').value = $('#fiyat').value = ''; tutarYaz(); listeYukle(); }
  };
  await aliciYukle(); await listeYukle();
}

/* =================== ÜRETİCİ =================== */
async function ekranRandevuAl() {
  const bugun = bugunTR();
  ciz(`<h2>Randevu al</h2><div class="kart"><p class="soluk">Randevu fiyatı sabitlemez; fiyat, ürününüz tartıldığı andaki fiyattır. Randevunuzu en geç 1 saat önce iptal edebilirsiniz.</p>
    <div class="satir">${[...Array(8).keys()].map(n => { const t = gunEkle(bugun, n); return `<button class="btn ikincil kucuk gun" data-t="${t}">${n === 0 ? 'Bugün' : new Date(t + 'T12:00:00Z').toLocaleDateString('tr-TR', { weekday: 'short', day: 'numeric', month: 'short' })}</button>`; }).join('')}</div>
    <div id="dilim" style="margin-top:16px"></div></div>`);
  const sec = t => { $$('.gun').forEach(b => b.classList.toggle('ikincil', b.dataset.t !== t)); dilimSecici($('#dilim'), t, async (bas, s) => { if (await guvenli(() => api('POST', '/randevular', { baslangic: bas }), `${s} randevunuz alındı.`)) menuSec(1); }); };
  $$('.gun').forEach(b => b.onclick = () => sec(b.dataset.t)); sec(bugun);
}
async function ekranRandevularim() {
  ciz(`<h2>Randevularım</h2><div class="kart tablo-kap" id="liste"></div>`);
  const l = await guvenli(() => api('GET', '/randevular')) || [];
  $('#liste').innerHTML = l.length ? `<table>${l.slice().reverse().map(r => `<tr><td><b>${saatYaz(r.baslangic)}</b></td><td>${etiket(r.durum, R_DURUM)}</td><td>${r.durum === 'ALINDI' ? `<button class="btn ikincil kucuk" data-id="${r.id}">İptal et</button>` : ''}</td></tr>`).join('')}</table>` : '<div class="bos">Randevunuz yok.</div>';
  $$('#liste button').forEach(b => b.onclick = async () => { if (await guvenli(() => api('POST', `/randevular/${b.dataset.id}/iptal`), 'Randevu iptal edildi.')) ekranRandevularim(); });
}
async function ekranEkstrem() {
  ciz(`<h2>Hesap ekstrem</h2><div class="kart" id="e"></div>`);
  const e = await guvenli(() => api('GET', `/ureticiler/${BEN.uretici.id}/ekstre`)); if (e) $('#e').innerHTML = ekstreHtml(e);
}
async function ekranFiyatGor() {
  ciz(`<h2>Günün fiyatları</h2><div class="kart" id="f"></div>`);
  $('#f').innerHTML = fiyatTablosu(await guvenli(() => api('GET', '/fiyatlar/bugun')));
}

/* =================== menü ve başlangıç =================== */
const EKRANLAR = {
  kantarci: [['⚖️', 'Yeni teslimat', ekranYeniTeslimat], ['⏳', 'Bekleyen teslimatlar', ekranBekleyen], ['📅', 'Randevular', ekranRandevuPersonel], ['✏️', 'Kabul sonrası düzeltme', () => ekranKesinDuzeltme()], ['🔑', 'Üretici hesapları', ekranUreticiHesap]],
  kalite_kontrolcu: [['🔬', 'Ölçüm kuyruğu', ekranOlcum], ['✏️', 'Ölçüm düzeltme', ekranOlcumDuzelt]],
  muhasebe: [['💰', 'Ödenmemişler', ekranOdenmemis], ['📒', 'Üretici cari', ekranCari], ['🧾', 'Ödemeler', ekranOdemeler], ['✏️', 'Fiyat farkı talebi', () => ekranKesinDuzeltme([['birim_fiyat', 'Birim fiyat']], 'Kabul edilmiş teslimatta fiyat farkı')]],
  yonetici: [['🌰', 'Genel görünüm', ekranOzet], ['🏷️', 'Günün fiyatları', ekranFiyat], ['✅', 'Talepler', ekranTalepler], ['📦', 'Stok', ekranStok], ['🤝', 'Komisyoncu satışı', ekranSatis], ['📊', 'Raporlar', ekranRaporlar], ['🧑‍🌾', 'Üreticiler', ekranUreticiYonet], ['👥', 'Kullanıcılar', ekranKullanicilar], ['⚙️', 'Ayarlar', ekranAyarlar], ['🔍', 'Denetim izi', ekranDenetim]],
  uretici: [['📅', 'Randevu al', ekranRandevuAl], ['🗓️', 'Randevularım', ekranRandevularim], ['📒', 'Hesap ekstrem', ekranEkstrem], ['🏷️', 'Günün fiyatları', ekranFiyatGor]],
};
function menuSec(i) {
  clearInterval(ZAMANLAYICI);
  $$('#menu button').forEach((b, j) => b.classList.toggle('aktif', i === j));
  EKRANLAR[BEN.rol][i][2]();
}
(async function basla() {
  if (!jeton()) return (location.href = '/');
  FistikSahnesi($('#logo3d'), { adet: 1, tek: true, sabit: true, aci: [0.25, 1.15, -0.6], kamera: 5.4, buyume: 1.25 });
  FistikSahnesi($('#yan3d'), { adet: 6, alan: [5, 7, 2], kamera: 9, buyume: 1.35 });
  BEN = await guvenli(() => api('GET', '/auth/ben'));
  if (!BEN) return;
  if (BEN.sifre_degistirilmeli) return cikis();
  $('#kimAd').textContent = BEN.uretici ? BEN.uretici.ad_soyad : BEN.kullanici_adi;
  $('#kimRol').textContent = ROL_ADI[BEN.rol];
  $('#menu').innerHTML = EKRANLAR[BEN.rol].map(([s, a]) => `<button><span>${s}</span>${a}</button>`).join('');
  $$('#menu button').forEach((b, i) => b.onclick = () => menuSec(i));
  menuSec(0);
})();
