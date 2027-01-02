(() => {
    const key = document.querySelector('[data-access]').dataset.access
    const check = async () => {
        if (document.hidden) return
        try {
            const query = new URLSearchParams({access:key})
            if (new URLSearchParams(location.search).get('copy') === 'draft') query.set('copy','draft')
            const result = await fetch('?' + query, {cache:'no-store',redirect:'error'})
            if (result.status === 204) return
            if (result.status === 409 && document.querySelector('#instructions textarea')?.value.trim()) {
                if (!document.querySelector('[data-changed]')) {
                    const draft=document.querySelector('#instructions textarea')
                    const warning=document.createElement('p')
                    warning.dataset.changed='yes'
                    warning.setAttribute('role','alert')
                    warning.textContent='The service changed. Copy your draft and refresh before saving.'
                    draft.setAttribute('aria-label','Your unsaved draft')
                    document.querySelector('#instructions').replaceChildren(warning,draft)
                }
                return
            }
            if (result.status === 409) return document.querySelector('[data-reopen]') ? location.replace(location.pathname) : location.reload()
        } catch {}
        const notice = document.createElement('p')
        notice.setAttribute('role','alert')
        notice.textContent = 'Access could not be confirmed. Reconnect and reopen this assignment from Services.'
        document.querySelector('main').replaceChildren(notice)
    }
    document.addEventListener('visibilitychange', check)
    window.addEventListener('pageshow', e => {if(e.persisted) check()})
    setInterval(check, 20000)
})()
