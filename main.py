import litellm
import json
import time
import re
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any

# Simple configuration
litellm.api_base = "http://localhost:11434"
litellm.api_key = "NA"

class Pipeline:
    """Simplified pipeline for local model orchestration"""
    
    def __init__(self, workspace_dir: str = None):
        self.workspace = Path(workspace_dir or f"./workspace_{int(time.time())}")
        self.workspace.mkdir(exist_ok=True)
        self.steps = []
        self.context = {}
    
    def call_model(self, model: str, prompt: str, temperature: float = 0.7) -> Dict[str, Any]:
        """Call model and extract thinking if present"""
        print(f"🤖 Calling {model}...")
        start_time = time.time()
        
        try:
            response = litellm.completion(
                model=f"ollama/{model}",
                messages=[{"role": "user", "content": prompt}],
                temperature=temperature
            )
            
            content = response.choices[0].message.content
            duration = time.time() - start_time
            
            # Extract thinking (simplified regex)
            thinking_match = re.search(r'<think>(.*?)</think>', content, re.DOTALL | re.IGNORECASE)
            thinking = thinking_match.group(1).strip() if thinking_match else None
            clean_content = re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL | re.IGNORECASE).strip()
            
            result = {
                'content': clean_content,
                'thinking': thinking,
                'duration': duration,
                'model': model
            }
            
            print(f"✅ Response received in {duration:.1f}s {'(with thinking)' if thinking else ''}")
            return result
            
        except Exception as e:
            print(f"❌ Error: {e}")
            return {'content': f"Error: {e}", 'thinking': None, 'duration': 0, 'model': model}
    
    def step(self, name: str, model: str, prompt: str, temperature: float = 0.7, save: bool = True) -> str:
        """Execute a pipeline step and return the response"""
        print(f"\n=== {name.upper()} ===")
        
        result = self.call_model(model, prompt, temperature)
        result['name'] = name
        result['timestamp'] = datetime.now()
        
        self.steps.append(result)
        self.context[name] = result['content']
        
        if save:
            self._save_step(result)
        
        return result['content']
    
    def _save_step(self, result: Dict[str, Any]):
        """Save step results to files"""
        step_dir = self.workspace / f"{len(self.steps):02d}_{result['name']}"
        step_dir.mkdir(exist_ok=True)
        
        # Save main files
        (step_dir / "response.txt").write_text(result['content'])
        (step_dir / "prompt.txt").write_text("")  # Could store if needed
        
        if result['thinking']:
            (step_dir / "thinking.txt").write_text(result['thinking'])
        
        # Simple metadata
        metadata = {
            'name': result['name'],
            'model': result['model'], 
            'duration': result['duration'],
            'has_thinking': result['thinking'] is not None
        }
        (step_dir / "meta.json").write_text(json.dumps(metadata, indent=2))
    
    def get(self, step_name: str) -> Optional[str]:
        """Get result from previous step"""
        return self.context.get(step_name)
    
    def save_final(self, content: str, filename: str = "result.txt") -> Path:
        """Save final output"""
        path = self.workspace / filename
        path.write_text(content)
        print(f"💾 Saved to: {path}")
        return path
    
    def summary(self):
        """Print execution summary"""
        total_time = sum(s['duration'] for s in self.steps)
        thinking_count = sum(1 for s in self.steps if s['thinking'])
        
        print(f"\n📊 SUMMARY")
        print(f"Steps: {len(self.steps)} | Time: {total_time:.1f}s | Thinking: {thinking_count}")
        print(f"Workspace: {self.workspace}")

class CodingWorkflow:
    """Simple coding workflow"""
    
    def __init__(self, pipeline: Pipeline = None):
        self.p = pipeline or Pipeline()
    
    def run(self, request: str, 
            planner: str = "qwen3:4b", 
            coder: str = "qwen2.5-coder:7b",
            reviewer: str = "qwq:32b") -> Dict[str, str]:
        """Run 3-step coding workflow"""
        
        print(f"🚀 Coding workflow: {request}")
        print(f"Models: {planner} → {coder} → {reviewer}")
        
        # Step 1: Plan
        plan = self.p.step(
            "plan", planner,
            f"Create a concise plan for: {request}\n"
            f"Include: overview, requirements, main components, implementation steps."
        )
        
        # Step 2: Code
        code = self.p.step(
            "code", coder,
            f"Write complete working code for:\n{plan}\n\n"
            f"Requirements: complete code, proper imports, error handling, clear comments.",
            temperature=0.6
        )
        
        # Step 3: Review
        review = self.p.step(
            "review", reviewer,
            f"<think>\nLet me review this code for:\n"
            f"1. Correctness and logic\n2. Error handling\n3. Code quality\n"
            f"4. Best practices\n5. Potential improvements\n</think>\n\n"
            f"Review and improve:\n```\n{code}\n```\n\nProvide improved version:",
            temperature=0.4
        )
        
        # Save final result
        self.p.save_final(review, "final_code.py")
        self.p.summary()
        
        return {
            'plan': plan,
            'initial_code': code, 
            'final_code': review,
            'workspace': str(self.p.workspace)
        }

# Convenience functions for quick usage
def quick_coding(request: str, models: tuple = None) -> Dict[str, str]:
    """Quick coding workflow with default models"""
    models = models or ("qwen3:4b", "qwen2.5-coder:7b", "qwen2.5:32b-instruct")
    return CodingWorkflow().run(request, *models)

def quick_step(model: str, prompt: str, temperature: float = 0.7) -> str:
    """Quick single step for testing"""
    return Pipeline().step("test", model, prompt, temperature, save=False)

# Example usage and testing
if __name__ == "__main__":
    # Quick test
    print("🧪 Testing thinking extraction...")
    test_response = """<think>I need to create a simple function.</think>
    
Here's the code:
```python
def hello():
    return "Hello World"
```"""
    
    thinking_match = re.search(r'<think>(.*?)</think>', test_response, re.DOTALL | re.IGNORECASE)
    print(f"Thinking found: {thinking_match is not None}")
    
    # Run workflow
    print("\n" + "="*50)
    request = "Create a password generator with options for length and complexity"
    
    try:
        result = quick_coding(request)
        print(f"\n✅ Workflow completed!")
        print(f"📁 Results in: {result['workspace']}")
        
        # Show brief preview
        print(f"\n📋 Plan preview: {result['plan'][:100]}...")
        print(f"💻 Final code preview: {result['final_code'][:200]}...")
        
    except Exception as e:
        print(f"❌ Failed: {e}")