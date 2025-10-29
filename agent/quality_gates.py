"""
Quality Gates - Hardcoded tests that artifacts must pass.

These are deterministic checks that the agent runs after every
tool execution to validate outputs before proceeding.
"""

import os
from typing import List, Optional, Dict, Any
from moviepy import VideoFileClip, AudioFileClip
from PIL import Image

from .models import QualityCheck, ArtifactType


class QualityGate:
    """Base class for quality checks."""
    
    def __init__(self, name: str):
        self.name = name
    
    def check(self, artifact_path: str, **params) -> QualityCheck:
        """Run the quality check. Must be implemented by subclasses."""
        raise NotImplementedError


class FileExistsGate(QualityGate):
    """Check if file exists and is readable."""
    
    def __init__(self):
        super().__init__("file_exists")
    
    def check(self, artifact_path: str, **params) -> QualityCheck:
        exists = os.path.exists(artifact_path)
        is_file = os.path.isfile(artifact_path) if exists else False
        size = os.path.getsize(artifact_path) if is_file else 0
        
        passed = exists and is_file and size > 0
        issues = []
        
        if not exists:
            issues.append(f"File does not exist: {artifact_path}")
        elif not is_file:
            issues.append(f"Path is not a file: {artifact_path}")
        elif size == 0:
            issues.append(f"File is empty (0 bytes): {artifact_path}")
        
        return QualityCheck(
            check_name=self.name,
            passed=passed,
            issues=issues,
            metadata={"size_bytes": size, "exists": exists}
        )


class VideoDurationGate(QualityGate):
    """Check video duration is within acceptable range."""
    
    def __init__(self):
        super().__init__("video_duration")
    
    def check(self, artifact_path: str, **params) -> QualityCheck:
        min_duration = params.get("min_duration", 0.5)
        max_duration = params.get("max_duration", 60.0)
        target_duration = params.get("target_duration")
        tolerance = params.get("tolerance", 0.5)  # seconds
        
        try:
            video = VideoFileClip(artifact_path)
            duration = video.duration
            video.close()
            
            issues = []
            passed = True
            
            if duration < min_duration:
                issues.append(f"Duration {duration:.2f}s below minimum {min_duration}s")
                passed = False
            elif duration > max_duration:
                issues.append(f"Duration {duration:.2f}s exceeds maximum {max_duration}s")
                passed = False
            
            if target_duration and abs(duration - target_duration) > tolerance:
                issues.append(f"Duration {duration:.2f}s differs from target {target_duration}s by more than {tolerance}s")
                # Don't fail for this, just warn
            
            return QualityCheck(
                check_name=self.name,
                passed=passed,
                score=1.0 if passed else 0.0,
                issues=issues,
                metadata={
                    "duration": duration,
                    "min_duration": min_duration,
                    "max_duration": max_duration,
                    "target_duration": target_duration
                }
            )
        except Exception as e:
            return QualityCheck(
                check_name=self.name,
                passed=False,
                issues=[f"Error reading video: {str(e)}"],
                metadata={}
            )


class AudioPresentGate(QualityGate):
    """Check if video has audio track."""
    
    def __init__(self):
        super().__init__("audio_present")
    
    def check(self, artifact_path: str, **params) -> QualityCheck:
        required = params.get("required", True)
        
        try:
            video = VideoFileClip(artifact_path)
            has_audio = video.audio is not None
            video.close()
            
            passed = has_audio if required else True
            issues = []
            
            if required and not has_audio:
                issues.append("Video has no audio track (expected audio)")
            
            return QualityCheck(
                check_name=self.name,
                passed=passed,
                issues=issues,
                metadata={"has_audio": has_audio, "required": required}
            )
        except Exception as e:
            return QualityCheck(
                check_name=self.name,
                passed=False,
                issues=[f"Error checking audio: {str(e)}"],
                metadata={}
            )


class AudioDurationGate(QualityGate):
    """Check audio duration is within range."""
    
    def __init__(self):
        super().__init__("audio_duration")
    
    def check(self, artifact_path: str, **params) -> QualityCheck:
        min_duration = params.get("min_duration", 0.5)
        max_duration = params.get("max_duration", 60.0)
        
        try:
            audio = AudioFileClip(artifact_path)
            duration = audio.duration
            audio.close()
            
            passed = min_duration <= duration <= max_duration
            issues = []
            
            if duration < min_duration:
                issues.append(f"Audio duration {duration:.2f}s below minimum {min_duration}s")
            elif duration > max_duration:
                issues.append(f"Audio duration {duration:.2f}s exceeds maximum {max_duration}s")
            
            return QualityCheck(
                check_name=self.name,
                passed=passed,
                score=1.0 if passed else 0.0,
                issues=issues,
                metadata={"duration": duration}
            )
        except Exception as e:
            return QualityCheck(
                check_name=self.name,
                passed=False,
                issues=[f"Error reading audio: {str(e)}"],
                metadata={}
            )


class ImageResolutionGate(QualityGate):
    """Check image resolution meets minimum requirements."""
    
    def __init__(self):
        super().__init__("image_resolution")
    
    def check(self, artifact_path: str, **params) -> QualityCheck:
        min_width = params.get("min_width", 720)
        min_height = params.get("min_height", 720)
        
        try:
            img = Image.open(artifact_path)
            width, height = img.size
            img.close()
            
            passed = width >= min_width and height >= min_height
            issues = []
            
            if width < min_width:
                issues.append(f"Width {width}px below minimum {min_width}px")
            if height < min_height:
                issues.append(f"Height {height}px below minimum {min_height}px")
            
            return QualityCheck(
                check_name=self.name,
                passed=passed,
                score=1.0 if passed else 0.0,
                issues=issues,
                metadata={"width": width, "height": height}
            )
        except Exception as e:
            return QualityCheck(
                check_name=self.name,
                passed=False,
                issues=[f"Error reading image: {str(e)}"],
                metadata={}
            )


class VideoResolutionGate(QualityGate):
    """Check video resolution meets minimum requirements."""
    
    def __init__(self):
        super().__init__("video_resolution")
    
    def check(self, artifact_path: str, **params) -> QualityCheck:
        min_width = params.get("min_width", 720)
        min_height = params.get("min_height", 720)
        
        try:
            video = VideoFileClip(artifact_path)
            width, height = video.size
            video.close()
            
            passed = width >= min_width and height >= min_height
            issues = []
            
            if width < min_width:
                issues.append(f"Width {width}px below minimum {min_width}px")
            if height < min_height:
                issues.append(f"Height {height}px below minimum {min_height}px")
            
            return QualityCheck(
                check_name=self.name,
                passed=passed,
                score=1.0 if passed else 0.0,
                issues=issues,
                metadata={"width": width, "height": height}
            )
        except Exception as e:
            return QualityCheck(
                check_name=self.name,
                passed=False,
                issues=[f"Error reading video: {str(e)}"],
                metadata={}
            )


class FaceDetectionGate(QualityGate):
    """Check if a face is present in image/video (optional, requires opencv)."""
    
    def __init__(self):
        super().__init__("face_detection")
        self.available = False
        try:
            import cv2
            self.cv2 = cv2
            self.available = True
        except ImportError:
            pass
    
    def check(self, artifact_path: str, **params) -> QualityCheck:
        if not self.available:
            return QualityCheck(
                check_name=self.name,
                passed=True,  # Skip check if opencv not available
                issues=["OpenCV not available, skipping face detection"],
                metadata={"skipped": True}
            )
        
        min_face_size = params.get("min_face_size", 100)  # pixels
        required = params.get("required", True)
        
        try:
            # Load image
            img = self.cv2.imread(artifact_path)
            if img is None:
                # Try as video (get first frame)
                video = VideoFileClip(artifact_path)
                frame = video.get_frame(0)
                video.close()
                img = self.cv2.cvtColor(frame, self.cv2.COLOR_RGB2BGR)
            
            # Convert to grayscale
            gray = self.cv2.cvtColor(img, self.cv2.COLOR_BGR2GRAY)
            
            # Load face cascade
            cascade_path = self.cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            face_cascade = self.cv2.CascadeClassifier(cascade_path)
            
            # Detect faces
            faces = face_cascade.detectMultiScale(gray, 1.3, 5)
            
            face_count = len(faces)
            large_faces = [f for f in faces if f[2] >= min_face_size and f[3] >= min_face_size]
            
            passed = len(large_faces) > 0 if required else True
            issues = []
            
            if required and face_count == 0:
                issues.append("No face detected in image/video")
            elif required and len(large_faces) == 0:
                issues.append(f"Face detected but too small (min size: {min_face_size}px)")
            
            return QualityCheck(
                check_name=self.name,
                passed=passed,
                score=1.0 if len(large_faces) > 0 else 0.0,
                issues=issues,
                metadata={
                    "faces_detected": face_count,
                    "large_faces": len(large_faces),
                    "face_sizes": [{"width": int(f[2]), "height": int(f[3])} for f in faces]
                }
            )
        except Exception as e:
            return QualityCheck(
                check_name=self.name,
                passed=not required,  # Pass if not required, fail if required
                issues=[f"Error detecting faces: {str(e)}"],
                metadata={}
            )


class QualityInspector:
    """Runs multiple quality gates on artifacts."""
    
    def __init__(self):
        self.gates = {
            "file_exists": FileExistsGate(),
            "video_duration": VideoDurationGate(),
            "audio_present": AudioPresentGate(),
            "audio_duration": AudioDurationGate(),
            "image_resolution": ImageResolutionGate(),
            "video_resolution": VideoResolutionGate(),
            "face_detection": FaceDetectionGate()
        }
    
    def inspect(self, artifact_path: str, 
                artifact_type: ArtifactType,
                checks: Optional[List[str]] = None,
                **params) -> List[QualityCheck]:
        """
        Run quality checks on an artifact.
        
        Args:
            artifact_path: Path to artifact
            artifact_type: Type of artifact (image, video, audio)
            checks: List of check names to run (None = auto-select based on type)
            **params: Parameters for individual checks
        
        Returns:
            List of QualityCheck results
        """
        # Auto-select checks based on artifact type
        if checks is None:
            checks = self._get_default_checks(artifact_type)
        
        results = []
        
        for check_name in checks:
            gate = self.gates.get(check_name)
            if gate:
                result = gate.check(artifact_path, **params)
                results.append(result)
            else:
                results.append(QualityCheck(
                    check_name=check_name,
                    passed=False,
                    issues=[f"Unknown check: {check_name}"]
                ))
        
        return results
    
    def _get_default_checks(self, artifact_type: ArtifactType) -> List[str]:
        """Get default quality checks for an artifact type."""
        if artifact_type == ArtifactType.VIDEO:
            return ["file_exists", "video_duration", "video_resolution"]
        elif artifact_type == ArtifactType.AUDIO:
            return ["file_exists", "audio_duration"]
        elif artifact_type == ArtifactType.IMAGE:
            return ["file_exists", "image_resolution"]
        else:
            return ["file_exists"]
    
    def all_passed(self, checks: List[QualityCheck]) -> bool:
        """Check if all quality checks passed."""
        return all(check.passed for check in checks)
    
    def get_issues(self, checks: List[QualityCheck]) -> List[str]:
        """Get all issues from quality checks."""
        issues = []
        for check in checks:
            issues.extend(check.issues)
        return issues


# Global singleton
QUALITY_INSPECTOR = QualityInspector()
