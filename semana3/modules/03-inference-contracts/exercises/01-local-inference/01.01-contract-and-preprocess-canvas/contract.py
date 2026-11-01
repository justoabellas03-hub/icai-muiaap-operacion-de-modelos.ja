from pydantic import BaseModel, Field, field_validator

class WineInputSchema(BaseModel):
    sample_id: in = Field(....., description="Unique identifier for the wine sample")
    fixed_acidity: float = Field(...., description="Fixed acidity of the wine sample" )
    volatile_