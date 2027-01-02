document.querySelectorAll('[data-editor-permissions]').forEach(permissions => {
    const role = permissions.form.elements.namedItem('role')
    const sync = () => {
        permissions.disabled = role.value !== 'editor'
    }
    sync()
    role.addEventListener('change', sync)
    window.addEventListener('pageshow', sync)
})
