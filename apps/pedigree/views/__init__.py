from .breeds import BreedBrowseView  # noqa: F401
from .children import (  # noqa: F401
    ChildCreateView, ChildDeleteView, ChildUpdateView, MediaBulkCreateView, TemperamentEditView,
)
from .dogs import (  # noqa: F401
    DogCreateView, DogDeleteView, DogDetailView, DogListView, DogUpdateView,
    DogToggleView, PedigreeChartView, SalesListView, SetCoverView,
)
from .litters import (  # noqa: F401
    LitterCreateView, LitterDeleteView, LitterDetailView, LitterListView, LitterPuppiesView, LitterUpdateView,
)
from .people import (  # noqa: F401
    PersonCreateView, PersonDeleteView, PersonDetailView, PersonListView, PersonUpdateView,
)
from .lookups import (  # noqa: F401
    LookupCreateView, LookupDeleteView, LookupIndexView, LookupListView, LookupUpdateView,
)
from .qr import DogQRImageView, DogQRView  # noqa: F401
