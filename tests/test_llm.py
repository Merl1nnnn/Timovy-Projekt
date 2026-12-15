"""HTTP contract with a local Ollama, without loading a model."""
import json

import httpx
import pytest

from parser.llm import LLMError, OllamaClient


def test_ollama_sends_schema_and_reads_content() -> None:
    schema = {'type': 'object'}
    def respond(request: httpx.Request) -> httpx.Response:
        import json
        body = json.loads(request.content)
        assert str(request.url) == 'http://127.0.0.1:11434/api/chat'
        assert body['format'] == schema
        assert body['messages'][0] == {'role': 'system', 'content': 'extract'}
        assert body['stream'] is False
        return httpx.Response(200, json={'message': {'content': '{}'}, 'prompt_eval_count': 123})
    client = OllamaClient('http://127.0.0.1:11434/', 'qwen2.5:1.5b')
    client.http.close()
    with httpx.Client(transport=httpx.MockTransport(respond)) as http:
        client.http = http
        assert client.complete('extract', [{'role': 'user', 'content': 'job'}], schema) == '{}'
        assert client.last_prompt_tokens == 123


@pytest.mark.parametrize('status,tokens,error', [(503, 0, 'HTTP 503'), (200, 4096, 'num_ctx')])
def test_ollama_rejects_server_error_and_full_context(status, tokens, error) -> None:
    client = OllamaClient('http://localhost:11434', 'qwen2.5:1.5b')
    client.http.close()
    def respond(request):
        return httpx.Response(status, json={'message': {'content': '{}'}, 'prompt_eval_count': tokens})
    with httpx.Client(transport=httpx.MockTransport(respond)) as http:
        client.http = http
        with pytest.raises(LLMError, match=error):
            client.complete('extract', [], {})


@pytest.mark.parametrize('reasons, calls', [(['stop'], 1), (['length', 'stop'], 2), (['length', 'length'], 2)])
def test_a_looping_reply_is_cut_and_tried_once_more_with_a_penalty(reasons, calls):
    seen = []
    def respond(request):
        seen.append(json.loads(request.content)['options'])
        return httpx.Response(200, json={'message': {'content': f'reply {len(seen)}'}, 'prompt_eval_count': 10,
                                         'done_reason': reasons[len(seen) - 1]})
    client = OllamaClient('http://localhost:11434', 'qwen2.5:7b')
    client.http = httpx.Client(transport=httpx.MockTransport(respond))
    if reasons[-1] == 'length':
        with pytest.raises(LLMError, match='зациклилась'):
            client.complete('s', [], {})
    else:
        assert client.complete('s', [], {}) == f'reply {calls}'
    assert len(seen) == calls and seen[0]['num_predict'] == 2048
    assert ['repeat_penalty' in options for options in seen] == [False, True][:calls]


def test_a_timeout_is_an_llm_error_so_the_run_goes_on():
    def respond(request):
        raise httpx.ReadTimeout('slow', request=request)
    client = OllamaClient('http://localhost:11434', 'qwen2.5:7b')
    client.http = httpx.Client(transport=httpx.MockTransport(respond))
    with pytest.raises(LLMError):
        client.complete('s', [], {})
