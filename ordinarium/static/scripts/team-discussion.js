(() => {
  const panel = document.getElementById('thread-panel');
  if (!panel?.showModal) return;
  const content = panel.querySelector('[data-comments]');
  const error = panel.querySelector('[role=alert]');
  const close = panel.querySelector('[data-close]');
  const headers = {'X-Discussion': '1'};
  let busy = false, link;
  async function load(url, post) {
    busy = true;
    close.disabled = true;
    error.textContent = '';
    try {
      const response = await fetch(url, {headers, ...post});
      if (!response.ok && response.headers.get('content-type')?.includes('application/json')) {
        error.textContent = (await response.json()).error;
        error.focus();
        return;
      }
      const fragment = document.createElement('template');
      fragment.innerHTML = await response.text();
      const thread = fragment.content.querySelector('[data-thread]');
      if (!response.ok || !thread) throw new Error();
      content.replaceChildren(thread);
      const count = Number(thread.dataset.total);
      if (count && !link.closest('#team-discussion')) {
        link.textContent = count + (count === 1 ? ' comment' : ' comments') +
          (thread.dataset.resolved === '1' ? ' · Resolved' : '');
      }
      if (!panel.open) panel.showModal();
      panel.scrollTop = 0;
      thread.querySelector('h2').focus({preventScroll:true});
    } catch {
      if (!post) location.assign(url);
      else {
        error.textContent = 'Could not confirm your change. Copy your draft before closing, or try again.';
        error.focus();
      }
    } finally {
      busy = false;
      close.disabled = false;
    }
  }
  document.addEventListener('click', event => {
    const anchor = event.target.closest('a[data-discuss]');
    if (!anchor || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (busy) return;
    link = anchor;
    load(anchor.href);
  });
  panel.addEventListener('submit', event => {
    event.preventDefault();
    if (busy) return;
    const form = event.target;
    const draft = panel.querySelector('textarea');
    if (!form.elements.body && draft?.value.trim()) {
      error.textContent = 'Post or clear your draft before resolving.';
      error.focus();
      return;
    }
    const body = new FormData(form);
    const controls = [...panel.querySelectorAll('button,textarea,select')];
    controls.forEach(el => el.disabled = true);
    load(form.getAttribute('action'), {method:'POST',body}).finally(() => controls.forEach(el => el.disabled = false));
  });
  panel.addEventListener('cancel', event => {
    if (busy || (panel.querySelector('textarea')?.value.trim() && !confirm('Discard this unsent comment?'))) event.preventDefault();
  });
  close.addEventListener('click', () => {
    if (panel.dispatchEvent(new Event('cancel',{cancelable:true}))) panel.close();
  });
  panel.addEventListener('close', () => link.focus());
})();
