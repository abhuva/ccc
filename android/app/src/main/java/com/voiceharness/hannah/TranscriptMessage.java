package com.voiceharness.hannah;

import org.json.JSONObject;

record TranscriptMessage(String id, String speaker, String body, String status, String toolCall) {
    static TranscriptMessage from(JSONObject data) {
        return new TranscriptMessage(data.optString("id"), data.optString("speaker"),
                data.optString("body"), data.optString("status"), data.optString("tool_call"));
    }
}
