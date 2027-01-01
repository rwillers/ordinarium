window.addEventListener('load', () => {
    const focus = new URLSearchParams(location.search).get('focus')
    if (focus) {
        const finding = [...document.querySelectorAll('[data-finding]')].find(node => node.dataset.finding === focus)
        const target = finding || document.getElementById('review-result')
        target?.focus()
        return
    }
    const key = new URLSearchParams(location.search).get('review_key')
    const row = Array.from(document.querySelectorAll('[data-plan-token]')).find(node =>
        [node.dataset.planToken,node.dataset.lessonKind,node.dataset.properKey].includes(key)
        || (key === 'offertory_sentence' && node.hasAttribute('data-offertory-row')))
    if (!row) {
        document.querySelector(key === 'pco' ? '#pco-action' : '.service-header-actions-toggle')?.focus()
        return
    }
    const details = row.closest('details')
    if (details) details.open = true
    const control = row.querySelector('input[name=ordinaries]:not(:checked)') || row.querySelector('[data-custom-edit], [data-service-option-edit]') || row.querySelector('input,button')
    row.scrollIntoView({block:'center'})
    control?.focus({preventScroll:true})
})
