let i18n={};
const saved=localStorage.getItem('lang')||document.documentElement.lang||'en';
async function loadLanguage(lang){const res=await fetch(`/static/i18n/${lang}.json`);i18n=await res.json();document.documentElement.lang=lang;document.querySelectorAll('[data-i18n]').forEach(el=>{if(i18n[el.dataset.i18n])el.textContent=i18n[el.dataset.i18n]});document.querySelectorAll('[data-i18n-placeholder]').forEach(el=>{if(i18n[el.dataset.i18nPlaceholder])el.placeholder=i18n[el.dataset.i18nPlaceholder]});}
async function setLanguage(lang){localStorage.setItem('lang',lang);await fetch(`/set-language/${lang}`,{method:'POST'}).catch(()=>{});await loadLanguage(lang);location.reload();}
document.querySelectorAll('[data-lang]').forEach(btn=>btn.addEventListener('click',()=>setLanguage(btn.dataset.lang)));
document.querySelector('.menu-toggle')?.addEventListener('click',()=>document.querySelector('.nav-links').classList.toggle('open'));
loadLanguage(saved);
window.appI18n={setLanguage, get:key=>i18n[key]||key};
