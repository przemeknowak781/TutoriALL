"""LLM Orchestrator - main brain of the tutorial system."""

import asyncio
import json
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

from loguru import logger

from ..actions.executor import ActionExecutor, ActionResult
from ..core.session import SessionStatus, Step, TutorialPlan, TutorialSession
from ..recording.screen_recorder import ScreenRecorder
from ..ui_recognition.hybrid_detector import HybridUIDetector
from .claude_client import ClaudeClient


class OrchestratorState(Enum):
    """State of the orchestrator."""

    IDLE = "idle"
    PLANNING = "planning"
    DISCOVERING = "discovering"
    EXECUTING = "executing"
    RECORDING = "recording"
    GENERATING = "generating"
    PAUSED = "paused"
    ERROR = "error"


@dataclass
class ExecutionContext:
    """Context for step execution."""

    session: TutorialSession
    current_step_index: int = 0
    screenshot: bytes | None = None
    last_result: ActionResult | None = None
    retry_count: int = 0
    max_retries: int = 3


class LLMOrchestrator:
    """
    Main orchestrator that coordinates all components.

    Responsibilities:
    - Plans tutorial steps using Claude
    - Executes steps with UI recognition
    - Handles errors and recovery
    - Generates narration script
    """

    def __init__(self):
        self.client = ClaudeClient()
        self.detector = HybridUIDetector(claude_client=self.client._async_client)
        self.executor = ActionExecutor()
        self.recorder = ScreenRecorder()
        self.state = OrchestratorState.IDLE
        self._prompts = self._load_prompts()

    def _load_prompts(self) -> dict[str, str]:
        """Load prompt templates."""
        prompts = {}
        prompts_dir = Path(__file__).parent / "prompts"

        for prompt_file in prompts_dir.glob("*.txt"):
            prompts[prompt_file.stem] = prompt_file.read_text(encoding="utf-8")

        return prompts

    async def create_tutorial(
        self,
        task: str,
        application: str,
        auto_execute: bool = True,
    ) -> TutorialSession:
        """
        Create a complete tutorial.

        Args:
            task: What the tutorial should demonstrate
            application: Target application name
            auto_execute: Whether to execute steps automatically

        Returns:
            TutorialSession with results
        """
        session = TutorialSession(task=task, application=application)

        try:
            # Phase 1: Planning
            session.status = SessionStatus.PLANNING
            logger.info(f"Planning tutorial: {task}")

            plan = await self.plan_tutorial(task, application)
            if not plan:
                session.status = SessionStatus.FAILED
                session.error = "Failed to create tutorial plan"
                return session

            session.plan = plan
            logger.info(f"Plan created with {len(plan.steps)} steps")

            if not auto_execute:
                return session

            # Phase 2: Discovery (execute without recording to learn the path)
            session.status = SessionStatus.DISCOVERING
            logger.info("Starting discovery phase...")

            discovery_success = await self._discovery_phase(session)
            if not discovery_success:
                logger.warning("Discovery had issues, but continuing to recording")

            # Phase 3: Recording
            session.status = SessionStatus.RECORDING
            logger.info("Starting recording phase...")

            await self._recording_phase(session)

            # Phase 4: Generate narration
            session.status = SessionStatus.GENERATING_SCRIPT
            logger.info("Generating narration script...")

            await self._generate_narration(session)

            session.status = SessionStatus.COMPLETED
            logger.info(f"Tutorial completed: {session.video_path}")

        except Exception as e:
            logger.error(f"Tutorial creation failed: {e}")
            session.status = SessionStatus.FAILED
            session.error = str(e)

        return session

    async def plan_tutorial(self, task: str, application: str) -> TutorialPlan | None:
        """
        Create a plan for the tutorial.

        Uses Claude to break down the task into steps.
        """
        self.state = OrchestratorState.PLANNING

        prompt = self._prompts.get("planner", "") + f"""
Task: {task}
Application: {application}

Create a detailed step-by-step plan in JSON format.
"""

        response = await self.client.generate_json(prompt)

        if not response or "steps" not in response:
            logger.error("Failed to generate plan")
            return None

        # Convert response to TutorialPlan
        steps = []
        for step_data in response.get("steps", []):
            step = Step(
                id=f"step_{step_data.get('step_number', len(steps) + 1)}",
                description=step_data.get("target", ""),
                action_type=step_data.get("action_type", "click"),
                parameters=step_data.get("parameters", {}),
            )
            steps.append(step)

        return TutorialPlan(
            task=task,
            application=application,
            steps=steps,
        )

    async def _discovery_phase(self, session: TutorialSession) -> bool:
        """
        Execute steps without recording to learn the path.

        This phase allows the system to:
        - Discover UI element locations
        - Learn successful action sequences
        - Handle errors with user assistance
        """
        if not session.plan:
            return False

        context = ExecutionContext(session=session)
        all_success = True

        for i, step in enumerate(session.plan.steps):
            context.current_step_index = i
            context.retry_count = 0

            logger.info(f"Discovery step {i + 1}/{len(session.plan.steps)}: {step.description}")

            success = await self._execute_step(step, context)
            step.executed = True
            step.success = success

            if not success:
                all_success = False
                logger.warning(f"Step {i + 1} failed, attempting recovery...")

                recovered = await self._attempt_recovery(step, context)
                if not recovered:
                    logger.error(f"Could not recover from step {i + 1} failure")
                    # Continue anyway to try remaining steps

            # Small delay between steps
            await asyncio.sleep(0.5)

        return all_success

    async def _recording_phase(self, session: TutorialSession) -> bool:
        """
        Execute steps while recording.
        """
        if not session.plan:
            return False

        # Start recording
        video_path = session.session_dir / f"tutorial_{session.id}.mp4"
        await self.recorder.start_recording(video_path)

        try:
            for i, step in enumerate(session.plan.steps):
                # Mark timestamp before action
                self.recorder.mark_timestamp(
                    event=f"step_{i + 1}_start",
                    description=step.description,
                    action_type=step.action_type,
                )

                # Execute step
                context = ExecutionContext(session=session, current_step_index=i)
                await self._execute_step(step, context)

                # Mark timestamp after action
                self.recorder.mark_timestamp(
                    event=f"step_{i + 1}_end",
                    description=f"Completed: {step.description}",
                )

                await asyncio.sleep(0.3)

        finally:
            # Stop recording
            result = await self.recorder.stop_recording()
            session.video_path = result.video_path
            session.timestamps = [
                entry.to_dict() for entry in self.recorder.timestamps.entries
            ]

        return True

    async def _execute_step(self, step: Step, context: ExecutionContext) -> bool:
        """
        Execute a single step.
        """
        self.state = OrchestratorState.EXECUTING

        # Capture screenshot
        context.screenshot = await self.recorder.capture_screenshot()

        # Find target element using hybrid detection
        element = await self.detector.find_element(
            description=step.description,
            screenshot=context.screenshot,
        )

        if not element:
            # Try using Claude vision directly
            element = await self._find_with_vision(step, context.screenshot)

        if not element:
            logger.warning(f"Could not find element: {step.description}")
            step.error = "Element not found"
            return False

        # Execute the action
        result: ActionResult | None = None

        if step.action_type == "click":
            result = self.executor.click(element)
        elif step.action_type == "double_click":
            result = self.executor.double_click(element)
        elif step.action_type == "right_click":
            result = self.executor.right_click(element)
        elif step.action_type == "type":
            text = step.parameters.get("text", "")
            result = self.executor.type_text(text, element)
        elif step.action_type == "hotkey":
            keys = step.parameters.get("keys", [])
            result = self.executor.hotkey(*keys)
        elif step.action_type == "scroll":
            amount = step.parameters.get("amount", 3)
            result = self.executor.scroll(amount, element)
        elif step.action_type == "wait":
            seconds = step.parameters.get("seconds", 1)
            result = self.executor.wait(seconds)
        elif step.action_type == "drag":
            to_desc = step.parameters.get("to", "")
            to_element = await self.detector.find_element(to_desc)
            if to_element:
                result = self.executor.drag(from_element=element, to_element=to_element)

        if result:
            context.last_result = result
            return result.success

        return False

    async def _find_with_vision(self, step: Step, screenshot: bytes | None) -> Any:
        """
        Use Claude vision to find element when other methods fail.
        """
        if not screenshot:
            return None

        prompt = self._prompts.get("executor", "") + f"""
Step to execute:
- Action: {step.action_type}
- Target: {step.description}
- Parameters: {json.dumps(step.parameters)}

Look at the screenshot and identify the exact location of the target element.
"""

        response = await self.client.analyze_image(screenshot, prompt)

        try:
            # Parse response for element location
            data = json.loads(response)
            if data.get("element_found"):
                bounds = data.get("element", {}).get("bounds", {})
                if bounds:
                    from ..ui_recognition.base import BoundingBox, UIElement, UIElementType

                    return UIElement(
                        name=data["element"].get("name", step.description),
                        element_type=UIElementType.UNKNOWN,
                        bounds=BoundingBox(**bounds),
                        detection_method="vision",
                        confidence=data.get("confidence", 0.8),
                    )
        except Exception as e:
            logger.debug(f"Vision parsing failed: {e}")

        return None

    async def _attempt_recovery(self, step: Step, context: ExecutionContext) -> bool:
        """
        Attempt to recover from a failed step.
        """
        context.retry_count += 1

        if context.retry_count > context.max_retries:
            return False

        logger.info(f"Recovery attempt {context.retry_count}/{context.max_retries}")

        # Wait for UI to settle
        await asyncio.sleep(1)

        # Try again with fresh screenshot
        context.screenshot = await self.recorder.capture_screenshot()

        return await self._execute_step(step, context)

    async def _generate_narration(self, session: TutorialSession) -> bool:
        """
        Generate narration script from timestamps.
        """
        self.state = OrchestratorState.GENERATING

        if not session.timestamps:
            return False

        # Build events list for narration
        events = []
        for ts in session.timestamps:
            if "step_" in ts.get("event", "") and "start" in ts.get("event", ""):
                events.append({
                    "time": ts.get("time_formatted", "00:00:00"),
                    "event": ts.get("event", ""),
                    "description": ts.get("description", ""),
                })

        prompt = self._prompts.get("narrator", "") + f"""
{json.dumps(events, indent=2)}

Generate narration for each event in JSON format.
"""

        response = await self.client.generate_json(prompt)

        if response and "narrations" in response:
            # Update timestamps with narration
            narration_map = {
                n["event"]: n["narration"]
                for n in response["narrations"]
            }

            for ts in session.timestamps:
                event = ts.get("event", "")
                if event in narration_map:
                    ts["narration"] = narration_map[event]

            # Save updated script
            script_path = session.session_dir / f"script_{session.id}.json"
            script_path.write_text(json.dumps({
                "task": session.task,
                "application": session.application,
                "timestamps": session.timestamps,
            }, indent=2), encoding="utf-8")
            session.script_path = script_path

            return True

        return False

    def get_state(self) -> dict[str, Any]:
        """Get current orchestrator state."""
        return {
            "state": self.state.value,
            "is_recording": self.recorder.is_recording,
            "client_available": self.client.is_available,
        }
