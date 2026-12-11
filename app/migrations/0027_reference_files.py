from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('app', '0026_analysis_versioning'),
    ]

    operations = [
        migrations.AlterField(
            model_name='datasetfile',
            name='type',
            field=models.CharField(choices=[('singlecell_umifrac', 'UMI fractions (single-cell)'), ('functional-annotation', 'Functional annotation'), ('gene-annotation', 'Gene annotation'), ('gene-annotation-geneext', 'Gene annotation (GeneExt)'), ('preprocessing-report', 'Preprocessing report')], help_text='File type.', max_length=255),
        ),
        migrations.AlterField(
            model_name='globalfile',
            name='type',
            field=models.CharField(choices=[('go-basic-obo', 'Gene Ontology OBO file (basic version)'), ('tree-of-life', 'Tree of Life Newick file'), ('orthology', 'Orthology assignments')], help_text='File type.', max_length=255),
        ),
        migrations.AlterField(
            model_name='speciesfile',
            name='type',
            field=models.CharField(choices=[('Genome', 'Genome'), ('Proteome', 'Proteome'), ('DIAMOND', 'DIAMOND database')], help_text='File type.', max_length=255),
        ),
    ]
