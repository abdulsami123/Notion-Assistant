// Postman Tests
//Pre Request
// Set a default page_id if not already set
if (!pm.environment.get("test_page_id")) {
    // Setting a default for test_page_id
    pm.environment.set("test_page_id", "notion-page-123");
}

// Clear previous response data
pm.environment.unset("stream_content");
pm.environment.unset("run_id");
pm.environment.unset("stream_events");

// Post Request
// Test 1: Status code is 200
pm.test("Status code is 200 OK", function () {
    pm.response.to.have.status(200);
});

// Test 2: Response time is acceptable
pm.test("Response time is less than 30 seconds", function () {
    pm.expect(pm.response.responseTime).to.be.below(30000);
});

// Test 3: Correct content type for SSE
pm.test("Content-Type is text/event-stream", function () {
    pm.expect(pm.response.headers.get("Content-Type")).to.include("text/event-stream");
});

// Test 4: Cache-Control header is set correctly
pm.test("Cache-Control header is no-cache", function () {
    pm.expect(pm.response.headers.get("Cache-Control")).to.equal("no-cache");
});

// Test 5: Connection header is keep-alive
pm.test("Connection header is keep-alive", function () {
    pm.expect(pm.response.headers.get("Connection")).to.equal("keep-alive");
});

// Test 6: Parse SSE stream and validate structure
pm.test("SSE stream contains valid events", function () {
    const responseText = pm.response.text();
    
    // Split by double newline to get individual events
    const events = responseText.split('\n\n').filter(e => e.trim());
    
    pm.expect(events.length).to.be.above(0, "Stream should contain at least one event");
    
    let hasContent = false;
    let hasDone = false;
    let hasTerminator = false;
    let fullContent = "";
    let runId = null;
    
    events.forEach(event => {
        if (event.startsWith('data: ')) {
            const dataStr = event.substring(6); // Remove 'data: ' prefix
            
            if (dataStr === '[DONE]') {
                hasTerminator = true;
            } else {
                try {
                    const data = JSON.parse(dataStr);
                    
                    if (data.type === 'content') {
                        hasContent = true;
                        fullContent += data.data;
                        pm.expect(data).to.have.property('data');
                    } else if (data.type === 'done') {
                        hasDone = true;
                        pm.expect(data).to.have.property('run_id');
                        runId = data.run_id;
                    } else if (data.type === 'error') {
                        pm.expect(data).to.have.property('message');
                    }
                } catch (e) {
                    // Skip non-JSON events
                }
            }
        }
    });
    
    // Store for later tests
    pm.environment.set("stream_content", fullContent);
    if (runId) {
        pm.environment.set("run_id", runId);
    }
    pm.environment.set("stream_events", events.length.toString());
    
    pm.expect(hasContent, "Stream should contain content events").to.be.true;
    pm.expect(hasDone, "Stream should contain done event").to.be.true;
    pm.expect(hasTerminator, "Stream should end with [DONE]").to.be.true;
});

// Test 7: Validate content is not empty
pm.test("Stream content is not empty", function () {
    const content = pm.environment.get("stream_content");
    pm.expect(content).to.be.a('string');
    pm.expect(content.length).to.be.above(0);
});

// Test 8: Validate run_id exists
pm.test("Run ID was received", function () {
    const runId = pm.environment.get("run_id");
    pm.expect(runId).to.not.be.undefined;
    pm.expect(runId).to.not.be.null;
});

// Test 9: Count total events
pm.test("Stream contains multiple events", function () {
    const eventCount = parseInt(pm.environment.get("stream_events"));
    pm.expect(eventCount).to.be.above(2, "Should have at least content, done, and terminator");
});

// Test 10: Validate SSE format
pm.test("Events follow SSE format", function () {
    const responseText = pm.response.text();
    const lines = responseText.split('\n');
    
    let hasDataPrefix = false;
    lines.forEach(line => {
        if (line.startsWith('data: ')) {
            hasDataPrefix = true;
        }
    });
    
    pm.expect(hasDataPrefix).to.be.true;
});

// Log summary
console.log("=== Stream Summary ===");
console.log("Total events:", pm.environment.get("stream_events"));
console.log("Content length:", pm.environment.get("stream_content")?.length || 0);
console.log("Run ID:", pm.environment.get("run_id"));
console.log("First 200 chars:", pm.environment.get("stream_content")?.substring(0, 200));