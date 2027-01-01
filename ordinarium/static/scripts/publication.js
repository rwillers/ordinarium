for (const button of document.querySelectorAll('[data-copy-link]')) {
	button.addEventListener('click', async () => {
		const input = button.previousElementSibling
		const status = button.closest('article').querySelector('[role=status]')
		try {
			await navigator.clipboard.writeText(input.value)
			status.textContent = 'Link copied.'
		} catch {
			input.focus()
			input.select()
			status.textContent = 'Copy the selected link.'
		}
	})
}

// A new selection must be loaded and reviewed before the old form can submit.
const versions = document.querySelector('.publication select[name=version]')
const selection = document.querySelector('#publication-edition')
if (selection) {
    const audience = selection.querySelector('select[name=audience]')
    const sync = () => {
        const changedVersion = versions && versions.value !== selection.elements.version.value
        const changedContent = audience.value !== selection.elements.for_audience.value ||
            [...selection.querySelectorAll('input[name=section]')].some(field => field.checked !== field.defaultChecked)
        if (versions) {
            versions.form.elements.audience.value = audience.value
            document.querySelector('[data-load-version]').hidden = !changedVersion
        }
        document.querySelector('[data-edition-changed]').hidden = !changedContent
        for (const action of document.querySelectorAll('.publication button[name=action]')) {
            action.disabled = Boolean(changedVersion || (action.value === 'publish' && changedContent))
        }
    }
    versions?.addEventListener('change', sync)
    selection.addEventListener('change', sync)
    window.addEventListener('pageshow', sync)
    sync()
}
