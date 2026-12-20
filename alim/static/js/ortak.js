/* Ortak yardımcılar: API çağrısı, bildirim, pencere, biçimlendirme */
const API = '/api/v1';
function oturumKaydet(t) { sessionStorage.setItem('fistik_jeton', t); }
function jeton() { return sessionStorage.getItem('fistik_jeton'); }
function cikis() { sessionStorage.removeItem('fistik_jeton'); location.href = '/'; }

async function api(yontem, yol, govde, yetkili = true) {
  const h = { 'Content-Type': 'application/json' };
  if (yetkili && jeton()) h.Authorization = 'Token ' + jeton();
  const r = await fetch(API + yol, { method: yontem, headers: h, body: govde ? JSON.stringify(govde) : undefined });
  let veri = null;
  try { veri = await r.json(); } catch (_) { }
  if (r.status === 401 && yetkili) { cikis(); throw new Error('Oturum sona erdi.'); }
  if (!r.ok) { const e = new Error((veri && veri.mesaj) || 'Bir hata oluştu.'); e.kod = veri && veri.hata; throw e; }
  return veri;
}

function bildir(mesaj, hata = false) {
  const kap = document.getElementById('bildirimler');
  const d = document.createElement('div');
  d.className = 'bildirim' + (hata ? ' hata' : '');
  d.textContent = (hata ? '⚠️ ' : '✅ ') + mesaj;
  kap.appendChild(d);
  setTimeout(() => { d.style.transition = 'opacity .4s'; d.style.opacity = 0; setTimeout(() => d.remove(), 400); }, 3800);
}

function esc(s) { return String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])); }
function tl(s) { return s == null ? '—' : Number(s).toLocaleString('tr-TR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' ₺'; }
function kg(s) { return s == null ? '—' : Number(s).toLocaleString('tr-TR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + ' kg'; }
function saatYaz(iso) { return iso ? new Date(iso).toLocaleString('tr-TR', { dateStyle: 'short', timeStyle: 'short' }) : '—'; }
function bugunTR() { return new Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Istanbul' }).format(new Date()); }
function gunEkle(t, n) { const d = new Date(t + 'T12:00:00Z'); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); }
function haftaGunu(t) { return (new Date(t + 'T12:00:00Z').getUTCDay() + 6) % 7; }

/* Basit form penceresi: alanlar [{ad, etiket, tip, deger, secenekler}] → değerler */
function pencere(baslik, alanlar, onayYazisi = 'Kaydet') {
  return new Promise(coz => {
    const p = document.createElement('div');
    p.className = 'perde';
    // autocomplete: tarayıcı kayıtlı hesabı bu pencerelere kendiliğinden doldurmasın.
    // tip 'onay' tek bir onay kutusudur; rakam: n yalnızca rakam ve en fazla n hane kabul eder; yer silik örnektir.
    p.innerHTML = `<form class="pencere" autocomplete="off"><h3>${esc(baslik)}</h3>${alanlar.map(a => a.tip === 'secim'
      ? `<label>${esc(a.etiket)}</label><select name="${a.ad}">${a.secenekler.map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`).join('')}</select>`
      : a.tip === 'bilgi'
      ? `<p class="soluk" style="margin:12px 0 0">${esc(a.etiket)}</p>`
      : a.tip === 'onay'
      ? `<label class="onay-kutusu"><input type="checkbox" name="${a.ad}" ${a.zorunlu === false ? '' : 'required'}> ${esc(a.etiket)}</label>`
      : `<label>${esc(a.etiket)}</label><input name="${a.ad}" type="${a.tip || 'text'}" value="${esc(a.deger || '')}" autocomplete="${a.tip === 'password' ? 'new-password' : 'off'}"${a.yer ? ` placeholder="${esc(a.yer)}"` : ''} ${a.rakam ? `inputmode="numeric" maxlength="${a.rakam}" data-rakam="${a.rakam}"` : ''}${a.desen ? ` pattern="${a.desen}" data-desen-mesaj="${esc(a.desenMesaj || '')}"` : ''} ${a.ondalik != null ? `inputmode="decimal" data-ondalik="${a.ondalik}"${a.maks != null ? ` data-maks="${a.maks}"` : ''}` : ''} ${a.zorunlu === false ? '' : 'required'}>`).join('')}
      <div class="satir" style="margin-top:20px;justify-content:flex-end"><button type="button" class="btn ikincil">Vazgeç</button><button class="btn">${esc(onayYazisi)}</button></div></form>`;
    document.body.appendChild(p);
    const f = p.querySelector('form');
    f.querySelector('.ikincil').onclick = () => { p.remove(); coz(null); };
    f.onsubmit = e => { e.preventDefault(); const v = {}; alanlar.filter(a => a.tip !== 'bilgi').forEach(a => v[a.ad] = a.tip === 'onay' ? (f.elements[a.ad].checked ? 'evet' : '') : f.elements[a.ad].value.trim()); p.remove(); coz(v); };
    // desen: biçime uymayan değerde pencere kapanmaz, kutunun yanında Türkçe uyarı çıkar.
    f.querySelectorAll('input[data-desen-mesaj]').forEach(i => { i.oninvalid = () => i.setCustomValidity(i.validity.valueMissing ? '' : i.dataset.desenMesaj); i.addEventListener('input', () => i.setCustomValidity('')); });
    const ilk = f.querySelector('input,select'); if (ilk) ilk.focus();
  });
}
function onayla(mesaj) { return pencere(mesaj, [], 'Evet').then(v => v !== null); }

/* Sayı kutuları (B-12, B-42): yalnızca rakam ve tek bir virgül yazılabilir. Nokta tuşu (numpad dahil) virgül olur.
   data-ondalik = virgülden sonra en fazla kaç hane (ağırlık 1, para ve oran 2), data-maks = üst sınır (oranlarda 100).
   Telefonda inputmode="decimal" sayı klavyesini açar. Sunucu aynı kuralları ayrıca denetler. */
function sayiTemizle(v, basamak) {
  v = String(v).replace(/\./g, ',').replace(/[^\d,]/g, '');
  const i = v.indexOf(',');
  if (i >= 0) v = basamak > 0 ? v.slice(0, i + 1) + v.slice(i + 1).replace(/,/g, '').slice(0, basamak) : v.slice(0, i);
  return v;
}
function sayiKutusu(el, basamak, maks) {
  if (basamak == null) { delete el.dataset.ondalik; delete el.dataset.maks; el.inputMode = 'text'; return; }
  el.dataset.ondalik = basamak; el.inputMode = 'decimal';
  if (maks != null) el.dataset.maks = maks; else delete el.dataset.maks;
  el.value = sayiTemizle(el.value, basamak);
}
function sayiDuzenle(el) {
  const basamak = Number(el.dataset.ondalik), eski = el.value, imlec = el.selectionStart ?? eski.length;
  let yeni = sayiTemizle(eski, basamak);
  if (el.dataset.maks != null && yeni && Number(yeni.replace(',', '.')) > Number(el.dataset.maks)) yeni = el.dataset.onceki ?? '';
  if (yeni !== eski) {
    el.value = yeni;
    const konum = Math.max(0, Math.min(yeni.length, imlec - (eski.length - yeni.length)));
    try { el.setSelectionRange(konum, konum); } catch (_) { }
  }
  el.dataset.onceki = el.value;
}
document.addEventListener('input', e => { if (e.target.matches && e.target.matches('input[data-ondalik]')) sayiDuzenle(e.target); }, true);
/* TC ve telefon kutuları: yalnızca rakam, en fazla data-rakam hane. Sunucu TC'yi ayrıca denetler. */
document.addEventListener('input', e => { const el = e.target; if (el.matches && el.matches('input[data-rakam]')) { const t = el.value.replace(/\D/g, '').slice(0, +el.dataset.rakam); if (t !== el.value) el.value = t; } }, true);
document.addEventListener('focusin', e => { if (e.target.matches && e.target.matches('input[data-ondalik]')) e.target.dataset.onceki = e.target.value; });
