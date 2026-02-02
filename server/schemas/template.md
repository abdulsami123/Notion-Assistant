"""
Schema Templates for FastAPI Routes

Pydantic schemas for request/response validation.
Replace 'Resource' with your actual model name.
"""
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime
from typing import Optional


# ============================================================================
# Basic Schema Template
# ============================================================================

class ResourceBase(BaseModel):
    """Base schema with common fields"""
    name: str = Field(..., min_length=1, max_length=255, description="Resource name")
    description: Optional[str] = Field(None, max_length=1000, description="Resource description")
    is_active: bool = Field(True, description="Whether the resource is active")


class ResourceCreate(ResourceBase):
    """Schema for creating a resource"""
    # Add any additional fields required for creation
    pass


class ResourceUpdate(BaseModel):
    """Schema for updating a resource (all fields optional)"""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=1000)
    is_active: Optional[bool] = None


class ResourceResponse(ResourceBase):
    """Schema for resource responses"""
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    model_config = ConfigDict(from_attributes=True)


class ResourceListResponse(BaseModel):
    """Schema for paginated list responses"""
    items: list[ResourceResponse]
    total: int
    skip: int
    limit: int


# ============================================================================
# Advanced Schema Examples
# ============================================================================

class ResourceWithRelations(ResourceResponse):
    """Schema including related objects"""
    # Example: Include related entities
    # owner: Optional[UserResponse] = None
    # tags: List[TagResponse] = []
    pass


class ResourceDetail(ResourceResponse):
    """Detailed schema with additional computed fields"""
    # Example: Add computed fields
    # item_count: int
    # last_activity: Optional[datetime] = None
    pass


class ResourceFilter(BaseModel):
    """Schema for filtering resources"""
    name: Optional[str] = None
    is_active: Optional[bool] = None
    created_after: Optional[datetime] = None
    created_before: Optional[datetime] = None


# ============================================================================
# File Upload Schema Example
# ============================================================================

class FileUploadResponse(BaseModel):
    """Schema for file upload responses"""
    file_url: str
    file_name: str
    file_size: int
    content_type: str
    uploaded_at: datetime


# ============================================================================
# Bulk Operation Schemas
# ============================================================================

class BulkCreateRequest(BaseModel):
    """Schema for bulk creation"""
    resources: list[ResourceCreate]


class BulkDeleteRequest(BaseModel):
    """Schema for bulk deletion"""
    resource_ids: list[int] = Field(..., min_length=1)


class BulkOperationResponse(BaseModel):
    """Schema for bulk operation responses"""
    success_count: int
    failed_count: int
    errors: Optional[list[str]] = None


# ============================================================================
# Common Field Validators Example
# ============================================================================

from pydantic import field_validator, model_validator

class ResourceCreateWithValidation(ResourceBase):
    """Schema with custom validation"""
    price: float = Field(..., gt=0, description="Price must be positive")
    quantity: int = Field(..., ge=0, description="Quantity must be non-negative")
    
    @field_validator('name')
    @classmethod
    def name_must_not_contain_special_chars(cls, v: str) -> str:
        """Validate name doesn't contain special characters"""
        if not v.replace(' ', '').isalnum():
            raise ValueError('Name must contain only alphanumeric characters and spaces')
        return v
    
    @model_validator(mode='after')
    def check_price_and_quantity(self):
        """Cross-field validation"""
        if self.quantity > 0 and self.price <= 0:
            raise ValueError('Price must be positive when quantity is greater than 0')
        return self


# ============================================================================
# Error Response Schemas
# ============================================================================

class ErrorResponse(BaseModel):
    """Standard error response"""
    detail: str
    error_code: Optional[str] = None


class ValidationErrorResponse(BaseModel):
    """Validation error response"""
    detail: str
    errors: list[dict]