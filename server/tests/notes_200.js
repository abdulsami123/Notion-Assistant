// Postman Tests
// Post Request
pm.test("Status code is 200", function () {
    pm.response.to.have.status(200);
});

pm.test("Response time is less than 2000ms", function () {
    pm.expect(pm.response.responseTime).to.be.below(2000);
});

pm.test("Response has correct structure", function () {
    var jsonData = pm.response.json();
    pm.expect(jsonData).to.have.property('pages');
    pm.expect(jsonData).to.have.property('total_pages');
    pm.expect(jsonData).to.have.property('current_page');
    pm.expect(jsonData).to.have.property('page_size');
    pm.expect(jsonData).to.have.property('has_next');
    pm.expect(jsonData).to.have.property('has_previous');
});

pm.test("Pages is an array", function () {
    var jsonData = pm.response.json();
    pm.expect(jsonData.pages).to.be.an('array');
});

pm.test("Current page is 1", function () {
    var jsonData = pm.response.json();
    pm.expect(jsonData.current_page).to.eql(1);
});

pm.test("Has previous is false", function () {
    var jsonData = pm.response.json();
    pm.expect(jsonData.has_previous).to.be.false;
});

pm.test("Each page has correct structure", function () {
    var jsonData = pm.response.json();
    if (jsonData.pages.length > 0) {
        var page = jsonData.pages[0];
        pm.expect(page).to.have.property('page_id');
        pm.expect(page).to.have.property('page_title');
        pm.expect(page).to.have.property('total_chunks');
        pm.expect(page).to.have.property('chunks');
        
        // Save page_id for later tests
        pm.environment.set("test_page_id", page.page_id);
    }
});

pm.test("No embedding field in response", function () {
    var jsonData = pm.response.json();
    if (jsonData.pages.length > 0 && jsonData.pages[0].chunks.length > 0) {
        var chunk = jsonData.pages[0].chunks[0];
        pm.expect(chunk).to.not.have.property('embedding');
    }
});

pm.test("Chunks are ordered by chunk_index", function () {
    var jsonData = pm.response.json();
    if (jsonData.pages.length > 0 && jsonData.pages[0].chunks.length > 1) {
        var chunks = jsonData.pages[0].chunks;
        for (let i = 1; i < chunks.length; i++) {
            pm.expect(chunks[i].chunk_index).to.be.at.least(chunks[i-1].chunk_index);
        }
    }
});