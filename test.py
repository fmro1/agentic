import streamlit as st
import litellm
import json
import time
import re
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any
import os

# Configure page
st.set_page_config(
    page_title="AI Coding Pipeline",
    page_icon="🤖",
    layout="wide"
)

# Configure LiteLLM (you can make this configurable later)
litellm.api_base = "http://localhost:11434"
litellm.api_key = "NA"

# Simplified Pipeline class (embedded for demo)
class Pipeline:
    def __init__(self, workspace_dir: str = None):
        self.workspace = Path(workspace_dir or f"./workspace_{int(time.time())}")
        self.workspace.mkdir(exist_ok=True)
        self.steps = []
        self.context = {}
    
    def call_model(self, model: str, prompt: str, temperature: float = 0.7) -> Dict[str, Any]:
        start_time = time.time()
        
        try:
            response = litellm.completion(
                model=f"ollama/{model}",
                messages=[{"role": "user", "content": prompt}],
                temperature=temperature
            )
            
            content = response.choices[0].message.content
            duration = time.time() - start_time
            
            # Extract thinking
            thinking_match = re.search(r'<think>(.*?)</think>', content, re.DOTALL | re.IGNORECASE)
            thinking = thinking_match.group(1).strip() if thinking_match else None
            clean_content = re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL | re.IGNORECASE).strip()
            
            return {
                'content': clean_content,
                'thinking': thinking,
                'duration': duration,
                'model': model,
                'success': True
            }
            
        except Exception as e:
            return {
                'content': f"Error: {e}", 
                'thinking': None, 
                'duration': time.time() - start_time,
                'model': model,
                'success': False,
                'error': str(e)
            }
    
    def step(self, name: str, model: str, prompt: str, temperature: float = 0.7) -> Dict[str, Any]:
        result = self.call_model(model, prompt, temperature)
        result['name'] = name
        result['timestamp'] = datetime.now()
        
        self.steps.append(result)
        self.context[name] = result['content']
        
        return result

class CodingWorkflow:
    def __init__(self):
        self.pipeline = None
    
    def run(self, request: str, planner: str, coder: str, reviewer: str, 
            progress_callback=None) -> Dict[str, Any]:
        
        self.pipeline = Pipeline()
        results = {'steps': [], 'workspace': str(self.pipeline.workspace)}
        
        steps = [
            ("Planning", planner, f"Create a concise plan for: {request}\nInclude: overview, requirements, main components, implementation steps."),
            ("Coding", coder, None),  # Will be filled after planning
            ("Review", reviewer, None)  # Will be filled after coding
        ]
        
        for i, (step_name, model, prompt_template) in enumerate(steps):
            if progress_callback:
                progress_callback(i + 1, len(steps), f"Executing {step_name}...")
            
            # Create prompts dynamically
            if step_name == "Coding":
                plan = self.pipeline.context.get('Planning', '')
                prompt = f"Write complete working code for:\n{plan}\n\nRequirements: complete code, proper imports, error handling, clear comments."
                temp = 0.3
            elif step_name == "Review":
                code = self.pipeline.context.get('Coding', '')
                prompt = f"<think>\nLet me review this code for correctness, error handling, code quality, and best practices.\n</think>\n\nReview and improve:\n```\n{code}\n```\n\nProvide improved version:"
                temp = 0.4
            else:
                prompt = prompt_template
                temp = 0.7
            
            result = self.pipeline.step(step_name, model, prompt, temp)
            results['steps'].append(result)
        
        return results

# Initialize session state
if 'workflow_results' not in st.session_state:
    st.session_state.workflow_results = None
if 'running' not in st.session_state:
    st.session_state.running = False

# Main UI
st.title("🤖 AI Coding Pipeline")
st.markdown("*Generate code using multiple AI models in a pipeline*")

# Sidebar for configuration
with st.sidebar:
    st.header("⚙️ Configuration")
    
    # Model selection
    st.subheader("Models")
    planner_model = st.text_input("Planning Model", value="qwen3:4b", help="Model for creating the plan")
    coder_model = st.text_input("Coding Model", value="qwen2.5-coder:7b", help="Model for generating code")
    reviewer_model = st.text_input("Review Model", value="qwen2.5:32b-instruct", help="Model for reviewing code")
    
    # API Configuration
    st.subheader("API Settings")
    api_base = st.text_input("API Base URL", value="http://localhost:11434", help="Ollama API endpoint")
    
    # Update LiteLLM config
    litellm.api_base = api_base
    
    st.divider()
    
    # Quick examples
    st.subheader("💡 Example Requests")
    examples = [
        "Create a password generator with options for length and complexity",
        "Build a web scraper for news headlines that saves to CSV",
        "Make a simple REST API with Flask for a todo list",
        "Create a file organizer that sorts files by extension",
        "Build a simple chat application using WebSockets"
    ]
    
    for example in examples:
        if st.button(example, key=f"example_{hash(example)}", use_container_width=True):
            st.session_state.user_request = example

# Main content area
col1, col2 = st.columns([1, 1])

with col1:
    st.header("📝 Request")
    
    # Get user request
    user_request = st.text_area(
        "What do you want to build?",
        value=st.session_state.get('user_request', ''),
        height=100,
        placeholder="Describe the code you want to generate...",
        key="request_input"
    )
    
    # Run button
    if st.button("🚀 Run Pipeline", type="primary", disabled=st.session_state.running):
        if user_request.strip():
            st.session_state.running = True
            st.session_state.workflow_results = None
            
            # Progress tracking
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            def update_progress(step, total, message):
                progress = step / total
                progress_bar.progress(progress)
                status_text.text(f"Step {step}/{total}: {message}")
            
            try:
                workflow = CodingWorkflow()
                results = workflow.run(
                    user_request,
                    planner_model,
                    coder_model, 
                    reviewer_model,
                    progress_callback=update_progress
                )
                
                st.session_state.workflow_results = results
                status_text.success("✅ Pipeline completed successfully!")
                
            except Exception as e:
                st.error(f"❌ Pipeline failed: {str(e)}")
                status_text.error(f"Failed: {str(e)}")
            
            finally:
                st.session_state.running = False
                progress_bar.empty()
        else:
            st.warning("Please enter a request!")

with col2:
    st.header("📊 Status")
    
    if st.session_state.running:
        st.info("🔄 Pipeline is running...")
    elif st.session_state.workflow_results:
        results = st.session_state.workflow_results
        
        # Summary metrics
        total_time = sum(step['duration'] for step in results['steps'])
        thinking_count = sum(1 for step in results['steps'] if step.get('thinking'))
        success_count = sum(1 for step in results['steps'] if step.get('success', True))
        
        col_a, col_b, col_c = st.columns(3)
        with col_a:
            st.metric("Steps", f"{success_count}/{len(results['steps'])}")
        with col_b:
            st.metric("Time", f"{total_time:.1f}s")
        with col_c:
            st.metric("Thinking", thinking_count)
        
        # Step status
        for i, step in enumerate(results['steps']):
            with st.expander(f"Step {i+1}: {step['name']} ({step['model']})"):
                col_status, col_time = st.columns([3, 1])
                with col_status:
                    if step.get('success', True):
                        st.success(f"✅ {step['name']} completed")
                    else:
                        st.error(f"❌ {step['name']} failed")
                with col_time:
                    st.text(f"{step['duration']:.1f}s")
    else:
        st.info("👋 Ready to run your first pipeline!")

# Results Display
if st.session_state.workflow_results:
    st.header("📋 Results")
    
    results = st.session_state.workflow_results
    
    # Create tabs for each step
    tab_names = [step['name'] for step in results['steps']]
    tabs = st.tabs(tab_names + ["Final Code"])
    
    # Display each step
    for i, step in enumerate(results['steps']):
        with tabs[i]:
            col_content, col_thinking = st.columns([2, 1])
            
            with col_content:
                st.subheader(f"{step['name']} Output")
                if step.get('success', True):
                    st.code(step['content'], language='python' if 'code' in step['name'].lower() else 'text')
                else:
                    st.error(f"Error: {step.get('error', 'Unknown error')}")
            
            with col_thinking:
                if step.get('thinking'):
                    st.subheader("🧠 Model Thinking")
                    st.text_area(
                        "Thinking process:",
                        value=step['thinking'],
                        height=300,
                        key=f"thinking_{i}",
                        disabled=True
                    )
                else:
                    st.info("No thinking data for this step")
    
    # Final code tab
    with tabs[-1]:
        st.subheader("🎯 Final Generated Code")
        
        final_step = results['steps'][-1] if results['steps'] else None
        if final_step and final_step.get('success'):
            st.code(final_step['content'], language='python')
            
            # Download button
            st.download_button(
                label="📥 Download Code",
                data=final_step['content'],
                file_name="generated_code.py",
                mime="text/plain"
            )
        else:
            st.error("No final code available")
    
    # Workspace info
    st.info(f"📁 Workspace: {results['workspace']}")

# Footer
st.divider()
st.markdown("*Built with Streamlit and LiteLLM*")