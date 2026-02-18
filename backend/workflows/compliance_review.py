"""
BPMN Workflow Engine for Compliance Reviews.

Implements a simplified BPMN process for transaction compliance review
using state machine pattern (production would use SpiffWorkflow or Camunda).
"""
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
from typing import Optional


class WorkflowState(Enum):
    INITIAL_SCREENING = "initial_screening"
    DETAILED_INVESTIGATION = "detailed_investigation"
    MANAGER_REVIEW = "manager_review"
    SAR_FILING = "sar_filing"
    COMPLETED = "completed"


class WorkflowAction(Enum):
    START_REVIEW = "start_review"
    INVESTIGATE = "investigate"
    ESCALATE = "escalate"
    APPROVE = "approve"
    REJECT = "reject"
    FILE_SAR = "file_sar"


@dataclass
class WorkflowTransition:
    from_state: WorkflowState
    action: WorkflowAction
    to_state: WorkflowState
    requires_notes: bool = False
    requires_manager: bool = False


# BPMN Process Definition
COMPLIANCE_WORKFLOW_TRANSITIONS = [
    WorkflowTransition(
        WorkflowState.INITIAL_SCREENING,
        WorkflowAction.INVESTIGATE,
        WorkflowState.DETAILED_INVESTIGATION,
    ),
    WorkflowTransition(
        WorkflowState.INITIAL_SCREENING,
        WorkflowAction.ESCALATE,
        WorkflowState.MANAGER_REVIEW,
        requires_manager=True,
    ),
    WorkflowTransition(
        WorkflowState.DETAILED_INVESTIGATION,
        WorkflowAction.APPROVE,
        WorkflowState.COMPLETED,
        requires_notes=True,
    ),
    WorkflowTransition(
        WorkflowState.DETAILED_INVESTIGATION,
        WorkflowAction.ESCALATE,
        WorkflowState.MANAGER_REVIEW,
        requires_manager=True,
    ),
    WorkflowTransition(
        WorkflowState.DETAILED_INVESTIGATION,
        WorkflowAction.REJECT,
        WorkflowState.SAR_FILING,
        requires_notes=True,
    ),
    WorkflowTransition(
        WorkflowState.MANAGER_REVIEW,
        WorkflowAction.APPROVE,
        WorkflowState.COMPLETED,
        requires_notes=True,
    ),
    WorkflowTransition(
        WorkflowState.MANAGER_REVIEW,
        WorkflowAction.REJECT,
        WorkflowState.SAR_FILING,
        requires_notes=True,
    ),
    WorkflowTransition(
        WorkflowState.SAR_FILING,
        WorkflowAction.FILE_SAR,
        WorkflowState.COMPLETED,
        requires_notes=True,
    ),
]


@dataclass
class WorkflowInstance:
    review_id: str
    current_state: WorkflowState = WorkflowState.INITIAL_SCREENING
    history: list = field(default_factory=list)

    def get_available_actions(self) -> list[WorkflowAction]:
        return [
            t.action for t in COMPLIANCE_WORKFLOW_TRANSITIONS
            if t.from_state == self.current_state
        ]

    def execute_action(
        self, action: WorkflowAction, performed_by: str, notes: str = ""
    ) -> bool:
        for transition in COMPLIANCE_WORKFLOW_TRANSITIONS:
            if (
                transition.from_state == self.current_state
                and transition.action == action
            ):
                if transition.requires_notes and not notes:
                    raise ValueError(f"Action {action.value} requires notes")

                old_state = self.current_state
                self.current_state = transition.to_state
                self.history.append({
                    "from": old_state.value,
                    "to": self.current_state.value,
                    "action": action.value,
                    "by": performed_by,
                    "notes": notes,
                    "timestamp": datetime.now().isoformat(),
                })
                return True

        raise ValueError(
            f"Cannot execute {action.value} from state {self.current_state.value}"
        )

    @property
    def is_completed(self) -> bool:
        return self.current_state == WorkflowState.COMPLETED
