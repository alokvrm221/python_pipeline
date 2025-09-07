"""
JSON schema definitions for pipeline configuration validation.
"""

PIPELINE_SCHEMA = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "type": "object",
    "properties": {
        "name": {
            "type": "string",
            "description": "Pipeline name"
        },
        "description": {
            "type": "string",
            "description": "Pipeline description"
        },
        "version": {
            "type": "string",
            "description": "Pipeline version"
        },
        "execution_mode": {
            "type": "string",
            "enum": ["sequential", "parallel"],
            "default": "sequential",
            "description": "Pipeline execution mode"
        },
        "timeout": {
            "type": "number",
            "minimum": 0,
            "description": "Global timeout in seconds"
        },
        "tasks": {
            "type": "object",
            "patternProperties": {
                "^[a-zA-Z][a-zA-Z0-9_-]*$": {
                    "$ref": "#/definitions/task"
                }
            },
            "minProperties": 1,
            "description": "Task definitions"
        }
    },
    "required": ["tasks"],
    "additionalProperties": False,
    "definitions": {
        "task": {
            "type": "object",
            "properties": {
                "type": {
                    "type": "string",
                    "enum": ["python", "api", "llm"],
                    "description": "Task type"
                },
                "description": {
                    "type": "string",
                    "description": "Task description"
                },
                "dependencies": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    },
                    "description": "List of task IDs this task depends on"
                },
                "timeout": {
                    "type": "number",
                    "minimum": 0,
                    "description": "Task timeout in seconds"
                },
                "continue_on_failure": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether to continue pipeline if this task fails"
                },
                "required_inputs": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    },
                    "description": "List of required input keys"
                },
                "inputs": {
                    "type": "object",
                    "description": "Static input values"
                },
                "input_mapping": {
                    "type": "object",
                    "patternProperties": {
                        ".*": {
                            "type": "string"
                        }
                    },
                    "description": "Mapping from input keys to context keys"
                },
                "output_mapping": {
                    "type": "object",
                    "patternProperties": {
                        ".*": {
                            "type": "string"
                        }
                    },
                    "description": "Mapping from context keys to output keys"
                }
            },
            "required": ["type"],
            "allOf": [
                {
                    "if": {
                        "properties": {
                            "type": {
                                "const": "python"
                            }
                        }
                    },
                    "then": {
                        "$ref": "#/definitions/python_task"
                    }
                },
                {
                    "if": {
                        "properties": {
                            "type": {
                                "const": "api"
                            }
                        }
                    },
                    "then": {
                        "$ref": "#/definitions/api_task"
                    }
                },
                {
                    "if": {
                        "properties": {
                            "type": {
                                "const": "llm"
                            }
                        }
                    },
                    "then": {
                        "$ref": "#/definitions/llm_task"
                    }
                }
            ]
        },
        "python_task": {
            "type": "object",
            "properties": {
                "code": {
                    "type": "string",
                    "description": "Python code to execute"
                },
                "function_name": {
                    "type": "string",
                    "default": "execute",
                    "description": "Function name to call from the code"
                },
                "globals": {
                    "type": "object",
                    "description": "Global variables for code execution"
                }
            },
            "required": ["code"]
        },
        "api_task": {
            "type": "object",
            "properties": {
                "url": {
                    "type": "string",
                    "format": "uri",
                    "description": "API endpoint URL"
                },
                "method": {
                    "type": "string",
                    "enum": ["GET", "POST", "PUT", "DELETE", "PATCH"],
                    "default": "GET",
                    "description": "HTTP method"
                },
                "headers": {
                    "type": "object",
                    "patternProperties": {
                        ".*": {
                            "type": "string"
                        }
                    },
                    "description": "HTTP headers"
                },
                "query_params": {
                    "type": "object",
                    "description": "Query parameters"
                },
                "body_template": {
                    "type": "object",
                    "description": "Request body template"
                },
                "response_mapping": {
                    "type": "object",
                    "description": "Response field mapping"
                },
                "retry_count": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Number of retry attempts"
                },
                "retry_delay": {
                    "type": "number",
                    "minimum": 0,
                    "default": 1.0,
                    "description": "Delay between retries in seconds"
                }
            },
            "required": ["url"]
        },
        "llm_task": {
            "type": "object",
            "properties": {
                "provider": {
                    "type": "string",
                    "enum": ["openai", "mock"],
                    "default": "openai",
                    "description": "LLM provider"
                },
                "model": {
                    "type": "string",
                    "default": "gpt-3.5-turbo",
                    "description": "Model name"
                },
                "prompt_template": {
                    "type": "string",
                    "description": "Prompt template with variable placeholders"
                },
                "system_prompt": {
                    "type": "string",
                    "description": "System prompt"
                },
                "max_tokens": {
                    "type": "integer",
                    "minimum": 1,
                    "default": 1000,
                    "description": "Maximum tokens in response"
                },
                "temperature": {
                    "type": "number",
                    "minimum": 0,
                    "maximum": 2,
                    "default": 0.7,
                    "description": "Sampling temperature"
                },
                "api_key": {
                    "type": "string",
                    "description": "API key for the LLM provider"
                },
                "api_url": {
                    "type": "string",
                    "format": "uri",
                    "description": "Custom API URL"
                },
                "response_format": {
                    "type": "string",
                    "enum": ["text", "json"],
                    "default": "text",
                    "description": "Expected response format"
                },
                "retry_count": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 2,
                    "description": "Number of retry attempts"
                },
                "retry_delay": {
                    "type": "number",
                    "minimum": 0,
                    "default": 1.0,
                    "description": "Delay between retries in seconds"
                }
            },
            "required": ["prompt_template"]
        }
    }
}
