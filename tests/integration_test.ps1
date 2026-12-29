# Integration test: requires adapter on 11435 and Ollama on 11434 with qwen2.5-coder:7b
$ErrorActionPreference = "Stop"

$adapterUrl = if ($env:ADAPTER_BASE_URL) { $env:ADAPTER_BASE_URL } else { "http://127.0.0.1:11435" }

$body = @{
    model = "qwen2.5-coder:7b"
    stream = $false
    messages = @(
        @{
            role = "system"
            content = "You must respond using a tool call JSON only when asked to call get_weather."
        }
        @{
            role = "user"
            content = 'Call get_weather for Tehran. Reply ONLY with JSON: {"name":"get_weather","arguments":{"city":"Tehran"}}'
        }
    )
    tools = @(
        @{
            type = "function"
            function = @{
                name = "get_weather"
                description = "Get weather for a city"
                parameters = @{
                    type = "object"
                    properties = @{
                        city = @{ type = "string" }
                    }
                    required = @("city")
                }
            }
        }
    )
} | ConvertTo-Json -Depth 10

Write-Host "POST $adapterUrl/v1/chat/completions"
$response = Invoke-RestMethod -Method Post -Uri "$adapterUrl/v1/chat/completions" `
    -ContentType "application/json" -Body $body

$toolCalls = $response.choices[0].message.tool_calls
if (-not $toolCalls) {
    Write-Error "Expected choices[0].message.tool_calls but got: $($response | ConvertTo-Json -Depth 8)"
}

$name = $toolCalls[0].function.name
if ($name -ne "get_weather") {
    Write-Error "Expected tool name get_weather, got $name"
}

Write-Host "OK: tool_calls present with function.name=$name"
Write-Host ($response | ConvertTo-Json -Depth 8)

Write-Host "`n--- Streaming test ---"
$streamBody = $body | ConvertFrom-Json
$streamBody.stream = $true
$streamJson = $streamBody | ConvertTo-Json -Depth 10
$streamRaw = Invoke-WebRequest -UseBasicParsing -Method Post -Uri "$adapterUrl/v1/chat/completions" `
    -ContentType "application/json" -Body $streamJson
$contentType = $null
if ($streamRaw.Headers) {
    if ($streamRaw.Headers["Content-Type"]) {
        $contentType = $streamRaw.Headers["Content-Type"]
    } elseif ($streamRaw.Headers.GetEnumerator) {
        $contentType = ($streamRaw.Headers.GetEnumerator() | Where-Object { $_.Key -eq "Content-Type" } | Select-Object -First 1).Value
    }
}
if ($contentType -notmatch "text/event-stream") {
    Write-Error "Expected text/event-stream, got $contentType"
}
$streamText = [string]$streamRaw.Content
if ($streamText -notmatch "tool_calls") {
    Write-Error "Streaming response missing tool_calls chunks"
}
if ($streamText -notmatch "\[DONE\]") {
    Write-Error "Streaming response missing [DONE]"
}
Write-Host "OK: streaming SSE contains tool_calls and [DONE]"