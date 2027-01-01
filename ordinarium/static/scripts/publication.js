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
if (versions) {
	const syncVersion = () => {
		const changed = versions.value !== document.querySelector('.publication input[name=version]').value
		for (const action of document.querySelectorAll('.publication button[name=action]')) action.disabled = changed
		document.querySelector('[data-load-version]').hidden = !changed
	}
	versions.addEventListener('change', syncVersion)
	window.addEventListener('pageshow', syncVersion)
}
