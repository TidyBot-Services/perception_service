"""Perception service: HTTP facade for object detection.

Phase 1 (sim_passthrough): forwards /perceive to a sim's /perceive endpoint.
Future backends will replace ground-truth segmentation with real perception
(GroundedSAM, YOLO, SAM2) so dev code is unchanged when moving to hardware.
"""

__version__ = "0.1.0"
