// Open the export page when the toolbar icon is clicked. Nothing else runs in
// the background: no listeners besides this one, no network, no storage.
chrome.action.onClicked.addListener(() => {
  chrome.tabs.create({ url: chrome.runtime.getURL('export.html') });
});
