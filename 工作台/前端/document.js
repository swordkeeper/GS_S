(async function(){
  const doc = document.querySelector('#doc');
  try {
    const response = await fetch(location.pathname + '?raw');
    if(!response.ok) throw Error();
    const source = await response.text();
    document.title = decodeURIComponent(location.pathname.split('/').pop()) + ' · GS_S';
    const template = document.createElement('template');
    template.innerHTML = marked.parse(source);
    const allowed = new Set('H1 H2 H3 H4 H5 H6 P STRONG EM DEL BLOCKQUOTE CODE PRE A IMG HR BR UL OL LI TABLE THEAD TBODY TH TR TD'.split(' '));
    for(const el of template.content.querySelectorAll('*')) {
      if(!allowed.has(el.tagName)){el.remove();continue}
      const ref = el.getAttribute('href') || el.getAttribute('src');
      for(const attr of [...el.attributes]) el.removeAttribute(attr.name);
      if(ref){
        try{
          const url = new URL(ref,location.href);
          if(el.tagName==='A' && ['http:','https:'].includes(url.protocol)) el.href=url;
          if(el.tagName==='IMG' && url.origin===location.origin) el.src=url;
        }catch{}
      }
      if(/^H[1-6]$/.test(el.tagName)) el.id=el.textContent.trim().replaceAll(' ','-').toLowerCase();
    }
    doc.replaceChildren(template.content);
    document.getElementById(decodeURIComponent(location.hash.slice(1)))?.scrollIntoView();
  } catch {doc.textContent='暂时无法打开这份资料，请刷新或检查源文件。'}
})();
