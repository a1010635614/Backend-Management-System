import warnings

import pytest
from pydantic import ValidationError
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import AddConstraint

from app.core.database import Base
from app.models import User
from app.schemas import ProfileUpdate


def test_profile_normalization_precedes_lengths_and_distinguishes_omitted_null():
    result = ProfileUpdate(nickname='  名字  ', bio=' \n ').model_dump(exclude_unset=True)
    assert result == {'nickname': '名字', 'bio': None}
    assert ProfileUpdate().model_dump(exclude_unset=True) == {}
    assert ProfileUpdate(avatar_asset_id=None).model_dump(exclude_unset=True) == {'avatar_asset_id': None}
    assert ProfileUpdate(nickname=' '*100+'a'+' '*100).nickname == 'a'
    for values in ({'nickname':'x'*65}, {'bio':'x'*301}, {'email':'attacker@example.com'}, {'role':'admin'}):
        with pytest.raises(ValidationError): ProfileUpdate(**values)


def test_avatar_foreign_key_is_named_alterable_set_null_and_metadata_can_sort():
    constraint = next(iter(User.__table__.c.avatar_asset_id.foreign_keys)).constraint
    assert constraint.name == 'fk_users_avatar_asset_id'
    assert constraint.use_alter is True and constraint.ondelete == 'SET NULL'
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        names = [table.name for table in Base.metadata.sorted_tables]
    assert 'users' in names and 'assets' in names
    sql = str(AddConstraint(constraint).compile(dialect=postgresql.dialect()))
    assert 'ON DELETE SET NULL' in sql and 'fk_users_avatar_asset_id' in sql
