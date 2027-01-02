(() => {
    const key = document.querySelector('[data-access]').dataset.access
    const check = async () => {
        if (document.hidden) return
        try {
            const result = await fetch('?access=' + encodeURIComponent(key), {cache:'no-store',redirect:'error'})
            if (result.status === 204) return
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
